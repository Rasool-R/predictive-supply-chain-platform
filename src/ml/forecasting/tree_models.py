"""Global multi-series tree-based demand forecasters (Random Forest & XGBoost)."""

from __future__ import annotations

from typing import Any, Literal

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from xgboost import XGBRegressor

from src.ml.forecasting.features import (
    FEATURE_COLUMNS,
    add_calendar_covariates,
    build_causal_features,
)

TreeModelType = Literal["random_forest", "xgboost"]


class GlobalTreeForecaster:
    """Leakage-free recursive multi-horizon demand forecaster across multiple series."""

    def __init__(
        self,
        model_type: TreeModelType = "xgboost",
        random_state: int = 42,
        params: dict[str, Any] | None = None,
    ) -> None:
        self.model_type = model_type
        self.random_state = random_state
        self.name = "XGBoost" if model_type == "xgboost" else "RandomForest"
        self.series_to_code: dict[str, int] = {}
        self.residual_quantiles: dict[int, tuple[float, float]] = {}
        self.default_quantiles: tuple[float, float] = (0.0, 0.0)

        if model_type == "xgboost":
            default_params: dict[str, Any] = {
                "n_estimators": 300,
                "max_depth": 5,
                "learning_rate": 0.04,
                "subsample": 0.85,
                "colsample_bytree": 0.85,
                "min_child_weight": 5,
                "reg_alpha": 0.5,
                "reg_lambda": 1.0,
                "objective": "reg:squarederror",
                "random_state": random_state,
                "n_jobs": -1,
            }
            if params:
                default_params.update(params)
            self.estimator = XGBRegressor(**default_params)
        elif model_type == "random_forest":
            default_rf: dict[str, Any] = {
                "n_estimators": 200,
                "max_depth": 12,
                "min_samples_leaf": 5,
                "random_state": random_state,
                "n_jobs": -1,
            }
            if params:
                default_rf.update(params)
            self.estimator = RandomForestRegressor(**default_rf)
        else:
            raise ValueError(f"Unsupported model_type: {model_type}")

    def fit(self, train_panel: pd.DataFrame) -> GlobalTreeForecaster:
        """Fit global tree model strictly on pre-cutoff training observations."""
        featured, self.series_to_code = build_causal_features(train_panel)
        valid_train = featured.dropna(subset=FEATURE_COLUMNS + ["demand"]).copy()

        X_train = valid_train[FEATURE_COLUMNS]
        y_train = valid_train["demand"].to_numpy(dtype=float)

        self.estimator.fit(X_train, y_train)

        # Calibrate empirical 90% prediction interval quantiles from in-sample residuals
        in_sample_preds = np.clip(self.estimator.predict(X_train), 0.0, None)
        residuals = y_train - in_sample_preds
        q_low = float(np.quantile(residuals, 0.05))
        q_high = float(np.quantile(residuals, 0.95))
        self.default_quantiles = (q_low, q_high)
        return self

    def calibrate_horizon_intervals(self, oof_predictions: pd.DataFrame) -> None:
        """Calibrate horizon-specific 90% residual quantiles from walk-forward backtests."""
        if oof_predictions.empty or "y_true" not in oof_predictions.columns:
            return
        for step, grp in oof_predictions.groupby("horizon_step"):
            res = grp["y_true"].to_numpy(dtype=float) - grp["y_pred"].to_numpy(dtype=float)
            self.residual_quantiles[int(step)] = (
                float(np.quantile(res, 0.05)),
                float(np.quantile(res, 0.95)),
            )

    def _build_single_step_features(
        self,
        sid_code: int,
        history: list[float],
        cal_row: pd.Series,
    ) -> np.ndarray:
        """Assemble exact causal feature vector for a single future date using history buffer."""
        n = len(history)

        def _lag(k: int) -> float:
            return history[-k] if n >= k else history[0]

        def _roll(w: int) -> tuple[float, float, float]:
            window_vals = np.asarray(history[-w:] if n >= w else history, dtype=float)
            return (
                float(np.mean(window_vals)),
                float(np.std(window_vals, ddof=0)),
                float(np.max(window_vals)),
            )

        r7_mean, r7_std, r7_max = _roll(7)
        r14_mean, r14_std, r14_max = _roll(14)
        r28_mean, r28_std, r28_max = _roll(28)

        l7, l14, l21, l28 = _lag(7), _lag(14), _lag(21), _lag(28)

        row_values = [
            float(sid_code),
            float(cal_row["day_of_week"]),
            float(cal_row["dow_sin"]),
            float(cal_row["dow_cos"]),
            float(cal_row["day_of_month"]),
            float(cal_row["week_of_year"]),
            float(cal_row["woy_sin"]),
            float(cal_row["woy_cos"]),
            float(cal_row["month"]),
            float(cal_row["month_sin"]),
            float(cal_row["month_cos"]),
            float(cal_row["is_weekend"]),
            float(cal_row["is_holiday"]),
            float(cal_row["is_black_friday_window"]),
            _lag(1),
            _lag(2),
            _lag(3),
            l7,
            l14,
            l21,
            l28,
            r7_mean,
            r7_std,
            r7_max,
            r14_mean,
            r14_std,
            r14_max,
            r28_mean,
            r28_std,
            r28_max,
            (l7 + l14 + l21 + l28) / 4.0,
        ]
        return np.asarray(row_values, dtype=float)

    def predict_panel(
        self,
        train_panel: pd.DataFrame,
        future_panel: pd.DataFrame,
    ) -> pd.DataFrame:
        """Recursively predict multi-horizon demand using only causal history and future dates."""
        future_cal = add_calendar_covariates(future_panel)
        results: list[pd.DataFrame] = []

        for sid, fut_grp in future_cal.groupby("series_id", sort=False):
            fut_sorted = fut_grp.sort_values("date").reset_index(drop=True)
            hist_series = (
                train_panel.loc[train_panel["series_id"] == sid]
                .sort_values("date")["demand"]
                .tolist()
            )
            history_buffer: list[float] = [float(v) for v in hist_series]
            sid_code = self.series_to_code.get(str(sid), -1)

            preds: list[float] = []
            lowers: list[float] = []
            uppers: list[float] = []

            for _, cal_row in fut_sorted.iterrows():
                feat_vec = self._build_single_step_features(sid_code, history_buffer, cal_row)
                feat_df = pd.DataFrame([feat_vec], columns=FEATURE_COLUMNS)
                y_hat = float(np.clip(self.estimator.predict(feat_df)[0], 0.0, None))
                preds.append(y_hat)
                history_buffer.append(y_hat)

                step = int(cal_row["horizon_step"])
                q_low, q_high = self.residual_quantiles.get(step, self.default_quantiles)
                lowers.append(max(0.0, y_hat + q_low))
                uppers.append(max(y_hat, y_hat + q_high))

            out = fut_sorted[["series_id", "date", "horizon_step"]].copy()
            out["y_pred"] = preds
            out["lower_90"] = lowers
            out["upper_90"] = uppers
            out["model_name"] = self.name
            results.append(out)

        return pd.concat(results, ignore_index=True)

    def get_feature_importance(self) -> pd.DataFrame:
        """Return sorted feature importance scores for model interpretability."""
        importances = getattr(self.estimator, "feature_importances_", None)
        if importances is None:
            return pd.DataFrame(columns=["feature", "importance"])
        return (
            pd.DataFrame({"feature": FEATURE_COLUMNS, "importance": importances})
            .sort_values("importance", ascending=False)
            .reset_index(drop=True)
        )
