"""Tests for leakage-free feature engineering, baselines, tree models, and walk-forward metrics."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.ml.forecasting.baselines import (
    ExponentialSmoothingForecaster,
    MovingAverageForecaster,
    NaiveForecaster,
    SeasonalNaiveForecaster,
)
from src.ml.forecasting.evaluation import (
    compute_forecast_metrics,
    compute_mase_denominator,
    run_walk_forward_backtest,
)
from src.ml.forecasting.features import FEATURE_COLUMNS, build_causal_features
from src.ml.forecasting.tree_models import GlobalTreeForecaster


def _make_synthetic_panel(n_days: int = 160) -> pd.DataFrame:
    rng = np.random.default_rng(123)
    dates = pd.date_range("2018-01-01", periods=n_days, freq="D")
    rows = []
    for sid, stype, base in [
        ("ALL_MARKETPLACE", "marketplace", 120.0),
        ("health_beauty", "category", 25.0),
        ("watches_gifts", "category", 18.0),
    ]:
        dow_effect = np.where(dates.dayofweek < 5, 1.15, 0.70)
        trend = np.linspace(0.0, 8.0, n_days)
        noise = rng.normal(0.0, base * 0.12, size=n_days)
        demand = np.clip(base * dow_effect + trend + noise, 0.0, None).round(0)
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


def test_causal_features_have_zero_future_target_leakage() -> None:
    panel = _make_synthetic_panel(90)
    feat_original, mapping = build_causal_features(panel)

    # Mutate future target values after day 50 and ensure features on day 50 do not change
    cutoff_dt = pd.Timestamp("2018-02-20")
    mutated_panel = panel.copy()
    mutated_panel.loc[mutated_panel["date"] > cutoff_dt, "demand"] = 999999.0
    feat_mutated, _ = build_causal_features(mutated_panel, series_to_code=mapping)

    orig_at_cutoff = (
        feat_original.loc[feat_original["date"] <= cutoff_dt, FEATURE_COLUMNS]
        .reset_index(drop=True)
    )
    mut_at_cutoff = (
        feat_mutated.loc[feat_mutated["date"] <= cutoff_dt, FEATURE_COLUMNS]
        .reset_index(drop=True)
    )
    pd.testing.assert_frame_equal(orig_at_cutoff, mut_at_cutoff)


def test_forecast_metrics_and_mase_calculation() -> None:
    y_train = np.array([10, 12, 14, 16, 18, 20, 22, 12, 14, 16, 18, 20, 22, 24], dtype=float)
    denom = compute_mase_denominator(y_train, season_length=7)
    assert denom == pytest.approx(2.0)

    y_true = np.array([20.0, 30.0, 50.0])
    y_pred = np.array([22.0, 27.0, 51.0])
    lower = np.array([18.0, 25.0, 45.0])
    upper = np.array([25.0, 32.0, 55.0])

    metrics = compute_forecast_metrics(
        y_true, y_pred, mase_denom=denom, lower=lower, upper=upper
    )
    assert metrics["mae"] == pytest.approx(2.0)
    assert metrics["wape_pct"] == pytest.approx(6.0)
    assert metrics["mase"] == pytest.approx(1.0)
    assert metrics["bias_pct"] == pytest.approx(0.0)
    assert metrics["picp_90_pct"] == pytest.approx(100.0)


def test_baselines_and_recursive_xgboost_produce_non_negative_forecasts() -> None:
    panel = _make_synthetic_panel(120)
    cutoff = pd.Timestamp("2018-04-10")
    train_df = panel.loc[panel["date"] <= cutoff].copy()
    future_df = panel.loc[panel["date"] > cutoff].copy()
    future_df["horizon_step"] = (future_df["date"] - cutoff).dt.days

    for model in [
        NaiveForecaster(),
        SeasonalNaiveForecaster(7),
        MovingAverageForecaster(14),
        ExponentialSmoothingForecaster(7),
    ]:
        preds = model.predict_panel(train_df, future_df)
        assert len(preds) == len(future_df)
        assert (preds["y_pred"] >= 0.0).all()

    xgb = GlobalTreeForecaster(
        model_type="xgboost",
        params={"n_estimators": 30, "max_depth": 3},
    ).fit(train_df)
    xgb_preds = xgb.predict_panel(train_df, future_df)
    assert len(xgb_preds) == len(future_df)
    assert (xgb_preds["y_pred"] >= 0.0).all()
    assert (xgb_preds["upper_90"] >= xgb_preds["lower_90"]).all()


def test_walk_forward_backtest_runs_chronologically() -> None:
    panel = _make_synthetic_panel(150)
    res = run_walk_forward_backtest(panel, horizon=14, n_folds=2, step_days=14)
    assert len(res["cutoffs"]) == 2
    assert set(res["overall_category_summary"]["model_name"]) == {
        "Naive",
        "SeasonalNaive_7d",
        "MovingAverage_14d",
        "ExponentialSmoothing_7d",
        "RandomForest",
        "XGBoost",
    }
