"""Chronological walk-forward validation and forecasting evaluation metrics."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import numpy as np
import pandas as pd

from src.ml.forecasting.baselines import (
    ExponentialSmoothingForecaster,
    MovingAverageForecaster,
    NaiveForecaster,
    SeasonalNaiveForecaster,
)
from src.ml.forecasting.tree_models import GlobalTreeForecaster


def compute_mase_denominator(y_train: np.ndarray, season_length: int = 7) -> float:
    """Compute in-sample seasonal naive MAE scaling factor for MASE."""
    if len(y_train) <= season_length:
        diffs = np.abs(np.diff(y_train))
        return float(np.mean(diffs)) if len(diffs) > 0 else 1.0
    seasonal_diffs = np.abs(y_train[season_length:] - y_train[:-season_length])
    denom = float(np.mean(seasonal_diffs))
    return denom if denom > 1e-8 else 1.0


def compute_forecast_metrics(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    mase_denom: float = 1.0,
    lower: np.ndarray | None = None,
    upper: np.ndarray | None = None,
) -> dict[str, float]:
    """Compute MAE, RMSE, WAPE, MASE, Forecast Bias (%), and optional PICP."""
    y_t = np.asarray(y_true, dtype=float)
    y_p = np.asarray(y_pred, dtype=float)

    errors = y_t - y_p
    abs_errors = np.abs(errors)

    mae = float(np.mean(abs_errors))
    rmse = float(np.sqrt(np.mean(errors**2)))

    total_actual = float(np.sum(np.abs(y_t)))
    wape = float(np.sum(abs_errors) / total_actual * 100.0) if total_actual > 0 else np.nan
    bias_pct = (
        float(np.sum(y_p - y_t) / np.sum(y_t) * 100.0) if float(np.sum(y_t)) > 0 else np.nan
    )
    mase = float(mae / mase_denom) if mase_denom > 1e-8 else np.nan

    metrics: dict[str, float] = {
        "mae": round(mae, 4),
        "rmse": round(rmse, 4),
        "wape_pct": round(wape, 2) if not np.isnan(wape) else np.nan,
        "mase": round(mase, 4) if not np.isnan(mase) else np.nan,
        "bias_pct": round(bias_pct, 2) if not np.isnan(bias_pct) else np.nan,
    }

    if lower is not None and upper is not None:
        in_interval = (y_t >= np.asarray(lower, dtype=float)) & (
            y_t <= np.asarray(upper, dtype=float)
        )
        metrics["picp_90_pct"] = round(float(np.mean(in_interval) * 100.0), 2)
    else:
        metrics["picp_90_pct"] = np.nan

    return metrics


def generate_walk_forward_cutoffs(
    max_date: pd.Timestamp,
    horizon: int = 28,
    n_folds: int = 4,
    step_days: int = 14,
) -> list[pd.Timestamp]:
    """Generate chronological train cutoff dates for rolling-origin evaluation."""
    cutoffs: list[pd.Timestamp] = []
    for fold in range(n_folds - 1, -1, -1):
        cutoff = max_date - timedelta(days=horizon + fold * step_days)
        cutoffs.append(pd.Timestamp(cutoff))
    return cutoffs


def horizon_bucket(step: int) -> str:
    """Group forecast horizon steps into operational planning windows."""
    if step <= 7:
        return "1-7d (Short)"
    if step <= 14:
        return "8-14d (Medium)"
    return "15-28d (Extended)"


def run_walk_forward_backtest(
    panel_df: pd.DataFrame,
    horizon: int = 28,
    n_folds: int = 4,
    step_days: int = 14,
    random_state: int = 42,
) -> dict[str, Any]:
    """Benchmark statistical baselines, Random Forest, and XGBoost via walk-forward validation."""
    df = panel_df.copy()
    df["date"] = pd.to_datetime(df["date"])
    max_date = df["date"].max()
    cutoffs = generate_walk_forward_cutoffs(
        max_date=max_date, horizon=horizon, n_folds=n_folds, step_days=step_days
    )

    baselines = [
        NaiveForecaster(),
        SeasonalNaiveForecaster(season_length=7),
        MovingAverageForecaster(window=14),
        ExponentialSmoothingForecaster(seasonal_periods=7),
    ]

    all_oof_frames: list[pd.DataFrame] = []

    for fold_idx, cutoff in enumerate(cutoffs, start=1):
        horizon_end = cutoff + timedelta(days=horizon)
        train_df = df.loc[df["date"] <= cutoff].copy()
        test_df = df.loc[(df["date"] > cutoff) & (df["date"] <= horizon_end)].copy()
        test_df["horizon_step"] = (test_df["date"] - cutoff).dt.days

        # Precompute per-series training seasonal naive denominator for MASE
        denom_map: dict[str, float] = {}
        for sid, grp in train_df.groupby("series_id"):
            y_tr = grp.sort_values("date")["demand"].to_numpy(dtype=float)
            denom_map[str(sid)] = compute_mase_denominator(y_tr, season_length=7)

        fold_models: list[Any] = [
            *baselines,
            GlobalTreeForecaster(model_type="random_forest", random_state=random_state),
            GlobalTreeForecaster(model_type="xgboost", random_state=random_state),
        ]

        for model in fold_models:
            if isinstance(model, GlobalTreeForecaster):
                model.fit(train_df)
            preds = model.predict_panel(train_df, test_df)
            merged = test_df[["series_id", "series_type", "date", "horizon_step", "demand"]].merge(
                preds,
                on=["series_id", "date", "horizon_step"],
                how="inner",
            )
            merged = merged.rename(columns={"demand": "y_true"})
            merged["fold"] = fold_idx
            merged["cutoff_date"] = cutoff
            merged["mase_denom"] = merged["series_id"].map(denom_map)
            if "lower_90" not in merged.columns:
                merged["lower_90"] = np.nan
                merged["upper_90"] = np.nan
            all_oof_frames.append(merged)

    oof_df = pd.concat(all_oof_frames, ignore_index=True)
    oof_df["horizon_bucket"] = oof_df["horizon_step"].map(horizon_bucket)

    # 1. Overall model comparison across category-level series (primary granular benchmark)
    cat_oof = oof_df.loc[oof_df["series_type"] == "category"].copy()
    overall_rows = []
    for model_name, grp in cat_oof.groupby("model_name", sort=False):
        # Compute series-normalized MASE average alongside pooled WAPE/MAE/RMSE/Bias
        per_series_mase = []
        for _, sgrp in grp.groupby("series_id"):
            denom = float(sgrp["mase_denom"].iloc[0])
            per_series_mase.append(
                float(np.mean(np.abs(sgrp["y_true"] - sgrp["y_pred"]))) / denom
            )
        has_intervals = grp["lower_90"].notna().all()
        metrics = compute_forecast_metrics(
            y_true=grp["y_true"].to_numpy(),
            y_pred=grp["y_pred"].to_numpy(),
            mase_denom=1.0,
            lower=grp["lower_90"].to_numpy() if has_intervals else None,
            upper=grp["upper_90"].to_numpy() if has_intervals else None,
        )
        metrics["mase"] = round(float(np.mean(per_series_mase)), 4)
        overall_rows.append({"model_name": model_name, **metrics})

    overall_summary = (
        pd.DataFrame(overall_rows)
        .sort_values("wape_pct", ascending=True)
        .reset_index(drop=True)
    )

    # 2. Aggregate marketplace-level benchmark (ALL_MARKETPLACE)
    mkt_oof = oof_df.loc[oof_df["series_type"] == "marketplace"].copy()
    mkt_rows = []
    for model_name, grp in mkt_oof.groupby("model_name", sort=False):
        denom = float(grp["mase_denom"].iloc[0])
        has_intervals = grp["lower_90"].notna().all()
        metrics = compute_forecast_metrics(
            y_true=grp["y_true"].to_numpy(),
            y_pred=grp["y_pred"].to_numpy(),
            mase_denom=denom,
            lower=grp["lower_90"].to_numpy() if has_intervals else None,
            upper=grp["upper_90"].to_numpy() if has_intervals else None,
        )
        mkt_rows.append({"model_name": model_name, **metrics})

    marketplace_summary = (
        pd.DataFrame(mkt_rows)
        .sort_values("wape_pct", ascending=True)
        .reset_index(drop=True)
    )

    # 3. Horizon-specific comparison on categories
    horizon_rows = []
    for (model_name, bucket), grp in cat_oof.groupby(["model_name", "horizon_bucket"], sort=False):
        metrics = compute_forecast_metrics(
            y_true=grp["y_true"].to_numpy(),
            y_pred=grp["y_pred"].to_numpy(),
        )
        horizon_rows.append(
            {
                "model_name": model_name,
                "horizon_bucket": bucket,
                "mae": metrics["mae"],
                "rmse": metrics["rmse"],
                "wape_pct": metrics["wape_pct"],
                "bias_pct": metrics["bias_pct"],
            }
        )
    horizon_summary = pd.DataFrame(horizon_rows)

    return {
        "cutoffs": [str(c.date()) for c in cutoffs],
        "overall_category_summary": overall_summary,
        "marketplace_summary": marketplace_summary,
        "horizon_summary": horizon_summary,
        "oof_predictions": oof_df,
    }
