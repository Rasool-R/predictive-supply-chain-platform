"""Unit and leakage tests for TensorFlow/Keras PatchTST demand forecaster."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.ml.forecasting.patchtst import (
    PatchTSTConfig,
    PatchTSTForecaster,
    create_sliding_windows,
)


def _synthetic_multiscale_panel(n_days: int = 120) -> pd.DataFrame:
    rng = np.random.default_rng(99)
    dates = pd.date_range("2018-01-01", periods=n_days, freq="D")
    rows = []
    for sid, stype, scale in [
        ("ALL_MARKETPLACE", "marketplace", 220.0),
        ("health_beauty", "category", 18.0),
    ]:
        weekly = 1.0 + 0.25 * np.sin(2.0 * np.pi * np.arange(n_days) / 7.0)
        noise = rng.normal(0.0, scale * 0.08, size=n_days)
        demand = np.clip(scale * weekly + noise, 0.0, None).round(0)
        for dt, val in zip(dates, demand):
            rows.append(
                {
                    "date": dt,
                    "series_id": sid,
                    "series_type": stype,
                    "demand": float(val),
                    "net_revenue": float(val * 100.0),
                }
            )
    return pd.DataFrame(rows)


def test_sliding_windows_strictly_respect_chronological_boundaries() -> None:
    panel = _synthetic_multiscale_panel(80)
    X, Y, end_dates = create_sliding_windows(panel, lookback=28, horizon=14)
    # 80 - (28 + 14) + 1 = 39 windows per series * 2 series = 78 windows
    assert X.shape == (78, 28)
    assert Y.shape == (78, 14)
    assert len(end_dates) == 78

    # Verify first window for ALL_MARKETPLACE matches exact sequential slices
    first_series = (
        panel.loc[panel["series_id"] == "ALL_MARKETPLACE"]
        .sort_values("date")["demand"]
        .to_numpy(dtype=np.float32)
    )
    np.testing.assert_allclose(X[0], first_series[:28])
    np.testing.assert_allclose(Y[0], first_series[28:42])


def test_patchtst_fit_predict_and_serialization(tmp_path: Path) -> None:
    panel = _synthetic_multiscale_panel(110)
    cutoff = pd.Timestamp("2018-04-05")
    train_df = panel.loc[panel["date"] <= cutoff].copy()
    # Keep 14 horizon steps per series
    future_frames = []
    for sid, grp in panel.loc[panel["date"] > cutoff].groupby("series_id"):
        sub = grp.sort_values("date").head(14).copy()
        sub["horizon_step"] = range(1, 15)
        future_frames.append(sub)
    future_panel = pd.concat(future_frames, ignore_index=True)

    cfg = PatchTSTConfig(
        lookback=28,
        horizon=14,
        patch_len=7,
        stride=7,
        d_model=32,
        num_heads=2,
        num_layers=1,
        ff_dim=64,
        max_epochs=3,
        batch_size=16,
    )
    forecaster = PatchTSTForecaster(config=cfg).fit(train_df)
    preds = forecaster.predict_panel(train_df, future_panel)

    assert len(preds) == 28
    assert (preds["y_pred"] >= 0.0).all()
    assert (preds["upper_90"] >= preds["lower_90"]).all()

    # Check RevIN scale adaptation across 220/day vs 18/day series
    mkt_mean = float(preds.loc[preds["series_id"] == "ALL_MARKETPLACE", "y_pred"].mean())
    cat_mean = float(preds.loc[preds["series_id"] == "health_beauty", "y_pred"].mean())
    assert mkt_mean > 100.0
    assert cat_mean < 50.0

    # Save and reload artifact
    save_dir = tmp_path / "patchtst_artifact"
    forecaster.save(save_dir)
    reloaded = PatchTSTForecaster.load(save_dir)
    reloaded_preds = reloaded.predict_panel(train_df, future_panel)
    np.testing.assert_allclose(
        preds["y_pred"].to_numpy(),
        reloaded_preds["y_pred"].to_numpy(),
        rtol=1e-5,
        atol=1e-5,
    )


def test_patchtst_rejects_horizon_exceeding_trained_head() -> None:
    panel = _synthetic_multiscale_panel(90)
    cfg = PatchTSTConfig(lookback=28, horizon=7, patch_len=7, stride=7, max_epochs=2)
    forecaster = PatchTSTForecaster(config=cfg).fit(panel)

    future_too_long = pd.DataFrame(
        {
            "series_id": ["ALL_MARKETPLACE"] * 10,
            "date": pd.date_range("2018-04-01", periods=10, freq="D"),
            "horizon_step": list(range(1, 11)),
        }
    )
    with pytest.raises(ValueError, match="exceeds model horizon"):
        forecaster.predict_panel(panel, future_too_long)
