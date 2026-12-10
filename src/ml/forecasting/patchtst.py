"""PatchTST (Patch Time Series Transformer) implementation in TensorFlow / Keras.

Architecture references:
- Nie et al. (ICLR 2023): "A Time Series is Worth 64 Words: Long-term Forecasting
  with Transformers" (channel-independent patching + Transformer encoder).
- Kim et al. (ICLR 2022): "Reversible Instance Normalization for Accurate
  Time-Series Forecasting against Distribution Shift" (RevIN).
"""

from __future__ import annotations

import json
import os
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")

import keras
import numpy as np
import pandas as pd
import tensorflow as tf


@keras.utils.register_keras_serializable(package="supply_chain_forecasting")
class PatchEmbedding(keras.layers.Layer):
    """Segment univariate lookback windows into overlapping patches with positional embeddings."""

    def __init__(
        self,
        lookback: int,
        patch_len: int,
        stride: int,
        d_model: int,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        if patch_len > lookback:
            raise ValueError("patch_len cannot exceed lookback.")
        if stride < 1:
            raise ValueError("stride must be >= 1.")

        self.lookback = int(lookback)
        self.patch_len = int(patch_len)
        self.stride = int(stride)
        self.d_model = int(d_model)
        self.num_patches = ((self.lookback - self.patch_len) // self.stride) + 1

        self.projection = keras.layers.Dense(self.d_model, name="patch_linear_projection")

    def build(self, input_shape: tuple[int | None, ...]) -> None:
        self.pos_embedding = self.add_weight(
            name="learnable_pos_embedding",
            shape=(1, self.num_patches, self.d_model),
            initializer=keras.initializers.RandomNormal(stddev=0.02),
            trainable=True,
        )
        super().build(input_shape)

    def call(self, inputs: tf.Tensor) -> tf.Tensor:
        starts = range(0, self.lookback - self.patch_len + 1, self.stride)
        patches = keras.ops.stack(
            [inputs[:, s : s + self.patch_len] for s in starts],
            axis=1,
        )
        projected = self.projection(patches)
        return projected + self.pos_embedding

    def get_config(self) -> dict[str, Any]:
        config = super().get_config()
        config.update(
            {
                "lookback": self.lookback,
                "patch_len": self.patch_len,
                "stride": self.stride,
                "d_model": self.d_model,
            }
        )
        return config


@keras.utils.register_keras_serializable(package="supply_chain_forecasting")
class RevINNormalize(keras.layers.Layer):
    """Compute per-instance mean/std over the lookback window and normalize input."""

    def __init__(self, eps: float = 1e-5, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.eps = float(eps)

    def call(self, inputs: tf.Tensor) -> tuple[tf.Tensor, tf.Tensor, tf.Tensor]:
        mean = keras.ops.mean(inputs, axis=1, keepdims=True)
        var = keras.ops.var(inputs, axis=1, keepdims=True)
        stdev = keras.ops.sqrt(var + self.eps)
        normed = (inputs - mean) / stdev
        return normed, mean, stdev

    def get_config(self) -> dict[str, Any]:
        config = super().get_config()
        config.update({"eps": self.eps})
        return config


@keras.utils.register_keras_serializable(package="supply_chain_forecasting")
class RevINDenormalize(keras.layers.Layer):
    """Restore predicted normalized horizons back to the original series scale."""

    def call(self, inputs: list[tf.Tensor]) -> tf.Tensor:
        y_norm, mean, stdev = inputs
        return y_norm * stdev + mean


def build_patchtst_keras_model(
    lookback: int = 56,
    horizon: int = 28,
    patch_len: int = 8,
    stride: int = 4,
    d_model: int = 64,
    num_heads: int = 4,
    num_layers: int = 2,
    ff_dim: int = 128,
    dropout: float = 0.2,
    learning_rate: float = 1e-3,
    weight_decay: float = 1e-4,
) -> keras.Model:
    """Build and compile a channel-independent PatchTST Keras model with RevIN."""
    if d_model % num_heads != 0:
        raise ValueError("d_model must be divisible by num_heads.")

    inputs = keras.Input(shape=(lookback,), name="history_window")
    x_norm, mean, stdev = RevINNormalize(name="revin_norm")(inputs)

    x = PatchEmbedding(
        lookback=lookback,
        patch_len=patch_len,
        stride=stride,
        d_model=d_model,
        name="patch_embedding",
    )(x_norm)
    x = keras.layers.Dropout(dropout, name="embed_dropout")(x)

    key_dim = d_model // num_heads
    for layer_idx in range(num_layers):
        norm1 = keras.layers.LayerNormalization(epsilon=1e-5, name=f"enc_{layer_idx}_ln1")(x)
        attn = keras.layers.MultiHeadAttention(
            num_heads=num_heads,
            key_dim=key_dim,
            dropout=dropout,
            name=f"enc_{layer_idx}_mhsa",
        )(norm1, norm1)
        x = keras.layers.Add(name=f"enc_{layer_idx}_res1")(
            [x, keras.layers.Dropout(dropout, name=f"enc_{layer_idx}_drop1")(attn)]
        )

        norm2 = keras.layers.LayerNormalization(epsilon=1e-5, name=f"enc_{layer_idx}_ln2")(x)
        ffn = keras.layers.Dense(ff_dim, activation="gelu", name=f"enc_{layer_idx}_ffn1")(norm2)
        ffn = keras.layers.Dropout(dropout, name=f"enc_{layer_idx}_drop2")(ffn)
        ffn = keras.layers.Dense(d_model, name=f"enc_{layer_idx}_ffn2")(ffn)
        x = keras.layers.Add(name=f"enc_{layer_idx}_res2")(
            [x, keras.layers.Dropout(dropout, name=f"enc_{layer_idx}_drop3")(ffn)]
        )

    x = keras.layers.LayerNormalization(epsilon=1e-5, name="head_ln")(x)
    x = keras.layers.Flatten(name="head_flatten")(x)
    x = keras.layers.Dropout(dropout, name="head_dropout")(x)
    y_norm = keras.layers.Dense(horizon, name="direct_horizon_head")(x)

    outputs = RevINDenormalize(name="revin_denorm")([y_norm, mean, stdev])

    model = keras.Model(inputs=inputs, outputs=outputs, name="PatchTST")
    optimizer = keras.optimizers.AdamW(learning_rate=learning_rate, weight_decay=weight_decay)
    model.compile(optimizer=optimizer, loss=keras.losses.Huber(delta=1.0), metrics=["mae"])
    return model


def create_sliding_windows(
    panel_df: pd.DataFrame,
    lookback: int,
    horizon: int,
) -> tuple[np.ndarray, np.ndarray, list[pd.Timestamp]]:
    """Build causal (X, Y) sliding windows per series with target end timestamps."""
    X_list: list[np.ndarray] = []
    Y_list: list[np.ndarray] = []
    target_end_dates: list[pd.Timestamp] = []

    window_total = lookback + horizon
    for _, grp in panel_df.groupby("series_id", sort=False):
        grp_sorted = grp.sort_values("date")
        values = grp_sorted["demand"].to_numpy(dtype=np.float32)
        dates = pd.to_datetime(grp_sorted["date"]).tolist()
        n = len(values)
        if n < window_total:
            continue

        for start_idx in range(n - window_total + 1):
            split_idx = start_idx + lookback
            end_idx = split_idx + horizon
            X_list.append(values[start_idx:split_idx])
            Y_list.append(values[split_idx:end_idx])
            target_end_dates.append(pd.Timestamp(dates[end_idx - 1]))

    if not X_list:
        return (
            np.empty((0, lookback), dtype=np.float32),
            np.empty((0, horizon), dtype=np.float32),
            [],
        )

    return np.stack(X_list, axis=0), np.stack(Y_list, axis=0), target_end_dates


@dataclass
class PatchTSTConfig:
    """Hyperparameter and training configuration for PatchTST."""

    lookback: int = 56
    horizon: int = 28
    patch_len: int = 8
    stride: int = 4
    d_model: int = 64
    num_heads: int = 4
    num_layers: int = 2
    ff_dim: int = 128
    dropout: float = 0.2
    learning_rate: float = 1e-3
    weight_decay: float = 1e-4
    batch_size: int = 64
    max_epochs: int = 35
    patience: int = 6
    random_state: int = 42


class PatchTSTForecaster:
    """End-to-end PatchTST demand forecaster with chronological validation and intervals."""

    def __init__(self, config: PatchTSTConfig | None = None) -> None:
        self.config = config or PatchTSTConfig()
        self.name = "PatchTST"
        self.model: keras.Model | None = None
        self.residual_quantiles: dict[int, tuple[float, float]] = {}
        self.default_quantiles: tuple[float, float] = (0.0, 0.0)
        self.training_stats: dict[str, Any] = {}

    def fit(self, train_panel: pd.DataFrame) -> PatchTSTForecaster:
        """Train PatchTST using a strict chronological internal validation split."""
        keras.utils.set_random_seed(self.config.random_state)
        tf.random.set_seed(self.config.random_state)

        t0 = time.perf_counter()
        X_all, Y_all, end_dates = create_sliding_windows(
            train_panel,
            lookback=self.config.lookback,
            horizon=self.config.horizon,
        )
        if len(X_all) < 20:
            raise ValueError(
                f"Insufficient training windows ({len(X_all)}) for lookback={self.config.lookback}, "
                f"horizon={self.config.horizon}."
            )

        end_series = pd.Series(end_dates)
        max_train_date = end_series.max()
        val_cutoff = max_train_date - pd.Timedelta(days=self.config.horizon)

        train_mask = (end_series <= val_cutoff).to_numpy()
        val_mask = (end_series > val_cutoff).to_numpy()

        if int(train_mask.sum()) < 10 or int(val_mask.sum()) < 5:
            split_point = max(1, int(len(X_all) * 0.85))
            X_tr, Y_tr = X_all[:split_point], Y_all[:split_point]
            X_va, Y_va = X_all[split_point:], Y_all[split_point:]
        else:
            X_tr, Y_tr = X_all[train_mask], Y_all[train_mask]
            X_va, Y_va = X_all[val_mask], Y_all[val_mask]

        self.model = build_patchtst_keras_model(
            lookback=self.config.lookback,
            horizon=self.config.horizon,
            patch_len=self.config.patch_len,
            stride=self.config.stride,
            d_model=self.config.d_model,
            num_heads=self.config.num_heads,
            num_layers=self.config.num_layers,
            ff_dim=self.config.ff_dim,
            dropout=self.config.dropout,
            learning_rate=self.config.learning_rate,
            weight_decay=self.config.weight_decay,
        )

        callbacks = [
            keras.callbacks.EarlyStopping(
                monitor="val_loss",
                patience=self.config.patience,
                restore_best_weights=True,
            )
        ]

        history = self.model.fit(
            X_tr,
            Y_tr,
            validation_data=(X_va, Y_va),
            epochs=self.config.max_epochs,
            batch_size=self.config.batch_size,
            shuffle=True,
            verbose=0,
            callbacks=callbacks,
        )

        val_preds = np.clip(self.model.predict(X_va, verbose=0), 0.0, None)
        val_residuals = Y_va - val_preds
        self.default_quantiles = (
            float(np.quantile(val_residuals, 0.05)),
            float(np.quantile(val_residuals, 0.95)),
        )

        elapsed = time.perf_counter() - t0
        self.training_stats = {
            "total_params": int(self.model.count_params()),
            "train_windows": int(len(X_tr)),
            "val_windows": int(len(X_va)),
            "epochs_ran": int(len(history.history["loss"])),
            "best_val_loss": round(float(min(history.history["val_loss"])), 4),
            "train_seconds": round(elapsed, 2),
        }
        return self

    def calibrate_horizon_intervals(self, oof_predictions: pd.DataFrame) -> None:
        """Calibrate horizon-specific 90% prediction interval quantiles from backtests."""
        if oof_predictions.empty or "y_true" not in oof_predictions.columns:
            return
        for step, grp in oof_predictions.groupby("horizon_step"):
            res = grp["y_true"].to_numpy(dtype=float) - grp["y_pred"].to_numpy(dtype=float)
            self.residual_quantiles[int(step)] = (
                float(np.quantile(res, 0.05)),
                float(np.quantile(res, 0.95)),
            )

    def predict_panel(
        self,
        train_panel: pd.DataFrame,
        future_panel: pd.DataFrame,
    ) -> pd.DataFrame:
        """Predict direct multi-horizon demand for every series in future_panel."""
        if self.model is None:
            raise RuntimeError("PatchTSTForecaster must be fitted or loaded before inference.")

        series_ids: list[str] = []
        windows: list[np.ndarray] = []
        meta_frames: list[pd.DataFrame] = []

        for sid, fut_grp in future_panel.groupby("series_id", sort=False):
            fut_sorted = fut_grp.sort_values("date").reset_index(drop=True)
            if len(fut_sorted) > self.config.horizon:
                raise ValueError(
                    f"Requested horizon ({len(fut_sorted)}) exceeds model horizon "
                    f"({self.config.horizon})."
                )

            hist = (
                train_panel.loc[train_panel["series_id"] == sid]
                .sort_values("date")["demand"]
                .to_numpy(dtype=np.float32)
            )
            if len(hist) < self.config.lookback:
                pad_val = float(np.mean(hist)) if len(hist) > 0 else 0.0
                pad = np.full(self.config.lookback - len(hist), pad_val, dtype=np.float32)
                win = np.concatenate([pad, hist])
            else:
                win = hist[-self.config.lookback :]

            series_ids.append(str(sid))
            windows.append(win)
            meta_frames.append(fut_sorted[["series_id", "date", "horizon_step"]].copy())

        batch_X = np.stack(windows, axis=0)
        raw_preds = np.clip(self.model.predict(batch_X, verbose=0), 0.0, None)

        outputs: list[pd.DataFrame] = []
        for idx, meta_df in enumerate(meta_frames):
            h_len = len(meta_df)
            y_hat = raw_preds[idx, :h_len].astype(float)

            lowers = []
            uppers = []
            for step, pred_val in zip(meta_df["horizon_step"], y_hat):
                q_low, q_high = self.residual_quantiles.get(int(step), self.default_quantiles)
                lowers.append(max(0.0, float(pred_val) + q_low))
                uppers.append(max(float(pred_val), float(pred_val) + q_high))

            meta_df["y_pred"] = y_hat
            meta_df["lower_90"] = lowers
            meta_df["upper_90"] = uppers
            meta_df["model_name"] = self.name
            outputs.append(meta_df)

        return pd.concat(outputs, ignore_index=True)

    def save(self, artifact_dir: Path) -> None:
        """Persist Keras model weights/graph and calibration metadata."""
        if self.model is None:
            raise RuntimeError("Cannot save an unfitted PatchTSTForecaster.")
        artifact_dir.mkdir(parents=True, exist_ok=True)
        model_path = artifact_dir / "patchtst_model.keras"
        meta_path = artifact_dir / "patchtst_metadata.json"

        self.model.save(model_path)
        payload = {
            "config": asdict(self.config),
            "default_quantiles": list(self.default_quantiles),
            "residual_quantiles": {
                str(k): list(v) for k, v in self.residual_quantiles.items()
            },
            "training_stats": self.training_stats,
        }
        meta_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    @classmethod
    def load(cls, artifact_dir: Path) -> PatchTSTForecaster:
        """Load persisted PatchTST Keras model and calibration metadata."""
        model_path = artifact_dir / "patchtst_model.keras"
        meta_path = artifact_dir / "patchtst_metadata.json"

        payload = json.loads(meta_path.read_text(encoding="utf-8"))
        instance = cls(config=PatchTSTConfig(**payload["config"]))
        instance.model = keras.models.load_model(model_path)
        instance.default_quantiles = tuple(payload["default_quantiles"])  # type: ignore[assignment]
        instance.residual_quantiles = {
            int(k): (float(v[0]), float(v[1]))
            for k, v in payload["residual_quantiles"].items()
        }
        instance.training_stats = payload.get("training_stats", {})
        return instance
