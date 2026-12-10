"""Production data quality, drift (PSI), forecast degradation, and latency monitoring."""

from __future__ import annotations

import time
from collections.abc import Callable
from datetime import datetime, timezone
from typing import Any

import numpy as np
import pandas as pd

from src.ml.forecasting.evaluation import compute_forecast_metrics
from src.ml.forecasting.features import FEATURE_COLUMNS, build_causal_features


def check_input_data_quality(panel_df: pd.DataFrame) -> dict[str, Any]:
    """Audit raw panel completeness, negative targets, duplicates, and missing feature rates."""
    if panel_df.empty:
        return {
            "status": "FAIL",
            "total_rows": 0,
            "duplicate_keys": 0,
            "negative_demand_rows": 0,
            "missing_date_gaps": 0,
            "max_missing_feature_rate_pct": 100.0,
            "feature_missing_rates_pct": {},
        }

    df = panel_df.copy()
    df["date"] = pd.to_datetime(df["date"])

    dup_keys = int(df.duplicated(subset=["series_id", "date"]).sum())
    neg_demand = int((df["demand"] < 0).sum())

    missing_gaps = 0
    for _, grp in df.groupby("series_id"):
        expected_days = (grp["date"].max() - grp["date"].min()).days + 1
        actual_days = int(grp["date"].nunique())
        if actual_days < expected_days:
            missing_gaps += expected_days - actual_days

    featured, _ = build_causal_features(df)
    # Exclude initial 28-day warmup window per series when auditing missing feature rates
    post_warmup = featured.groupby("series_id", group_keys=False).apply(
        lambda g: g.sort_values("date").iloc[28:],
        include_groups=False,
    )
    missing_rates: dict[str, float] = {}
    for col in FEATURE_COLUMNS:
        if col in post_warmup.columns and len(post_warmup) > 0:
            missing_rates[col] = round(float(post_warmup[col].isna().mean() * 100.0), 4)
        else:
            missing_rates[col] = 0.0

    max_missing_rate = max(missing_rates.values()) if missing_rates else 0.0
    status = (
        "FAIL"
        if (dup_keys > 0 or neg_demand > 0 or max_missing_rate > 5.0)
        else "WARN"
        if (missing_gaps > 0 or max_missing_rate > 0.0)
        else "PASS"
    )

    return {
        "status": status,
        "total_rows": int(len(df)),
        "series_count": int(df["series_id"].nunique()),
        "duplicate_keys": dup_keys,
        "negative_demand_rows": neg_demand,
        "missing_date_gaps": missing_gaps,
        "max_missing_feature_rate_pct": max_missing_rate,
        "feature_missing_rates_pct": {k: v for k, v in missing_rates.items() if v > 0.0},
    }


def compute_psi(
    reference: np.ndarray,
    current: np.ndarray,
    n_bins: int = 10,
    eps: float = 1e-6,
) -> float:
    """Compute Population Stability Index (PSI) between reference and current distributions."""
    ref = np.asarray(reference, dtype=float)
    cur = np.asarray(current, dtype=float)
    ref = ref[np.isfinite(ref)]
    cur = cur[np.isfinite(cur)]

    if len(ref) < 5 or len(cur) < 5:
        return 0.0

    quantiles = np.linspace(0.0, 1.0, n_bins + 1)
    edges = np.unique(np.quantile(ref, quantiles))
    if len(edges) < 3:
        return 0.0

    edges[0] = -np.inf
    edges[-1] = np.inf

    ref_counts, _ = np.histogram(ref, bins=edges)
    cur_counts, _ = np.histogram(cur, bins=edges)

    ref_pct = np.clip(ref_counts / max(len(ref), 1), eps, None)
    cur_pct = np.clip(cur_counts / max(len(cur), 1), eps, None)

    psi = float(np.sum((cur_pct - ref_pct) * np.log(cur_pct / ref_pct)))
    return round(max(0.0, psi), 4)


def check_demand_data_drift(
    panel_df: pd.DataFrame,
    recent_window_days: int = 60,
    reference_window_days: int = 180,
) -> dict[str, Any]:
    """Evaluate per-series demand distribution drift (PSI) between prior and recent windows."""
    if panel_df.empty:
        return {"status": "PASS", "drifted_series_count": 0, "series_drift": []}

    df = panel_df.copy()
    df["date"] = pd.to_datetime(df["date"])
    max_dt = df["date"].max()
    recent_start = max_dt - pd.Timedelta(days=recent_window_days - 1)
    ref_end = recent_start - pd.Timedelta(days=1)
    ref_start = ref_end - pd.Timedelta(days=reference_window_days - 1)

    records: list[dict[str, Any]] = []
    for sid, grp in df.groupby("series_id", sort=True):
        ref_vals = grp.loc[
            (grp["date"] >= ref_start) & (grp["date"] <= ref_end), "demand"
        ].to_numpy(dtype=float)
        cur_vals = grp.loc[grp["date"] >= recent_start, "demand"].to_numpy(dtype=float)

        psi = compute_psi(ref_vals, cur_vals)
        ref_mean = float(np.mean(ref_vals)) if len(ref_vals) > 0 else 0.0
        cur_mean = float(np.mean(cur_vals)) if len(cur_vals) > 0 else 0.0
        mean_shift_pct = (
            round(((cur_mean - ref_mean) / ref_mean) * 100.0, 2) if ref_mean > 0 else 0.0
        )

        drift_level = "HIGH" if psi >= 0.25 else "MODERATE" if psi >= 0.10 else "LOW"
        records.append(
            {
                "series_id": str(sid),
                "reference_mean": round(ref_mean, 2),
                "recent_mean": round(cur_mean, 2),
                "mean_shift_pct": mean_shift_pct,
                "psi": psi,
                "drift_level": drift_level,
            }
        )

    high_cnt = sum(1 for r in records if r["drift_level"] == "HIGH")
    mod_cnt = sum(1 for r in records if r["drift_level"] == "MODERATE")
    status = "WARN" if high_cnt > 0 else "PASS"

    return {
        "status": status,
        "reference_window": f"{ref_start.date()} to {ref_end.date()}",
        "recent_window": f"{recent_start.date()} to {max_dt.date()}",
        "high_drift_series_count": high_cnt,
        "moderate_drift_series_count": mod_cnt,
        "series_drift": sorted(records, key=lambda r: r["psi"], reverse=True),
    }


def check_forecast_error_degradation(
    oof_df: pd.DataFrame,
    wape_degradation_threshold_pct: float = 5.0,
) -> dict[str, Any]:
    """Track fold-by-fold WAPE and Bias to detect model performance degradation over time."""
    if oof_df.empty:
        return {"status": "PASS", "models": []}

    cat_oof = oof_df.loc[oof_df["series_type"] == "category"].copy()
    if cat_oof.empty:
        cat_oof = oof_df.copy()

    model_reports: list[dict[str, Any]] = []
    any_degraded = False

    for model_name, grp in cat_oof.groupby("model_name", sort=True):
        fold_stats: list[dict[str, Any]] = []
        for fold_id, fgrp in grp.groupby("fold", sort=True):
            m = compute_forecast_metrics(
                y_true=fgrp["y_true"].to_numpy(dtype=float),
                y_pred=fgrp["y_pred"].to_numpy(dtype=float),
            )
            fold_stats.append(
                {
                    "fold": int(fold_id),
                    "cutoff_date": str(pd.to_datetime(fgrp["cutoff_date"].iloc[0]).date()),
                    "wape_pct": m["wape_pct"],
                    "mae": m["mae"],
                    "bias_pct": m["bias_pct"],
                }
            )

        if len(fold_stats) >= 2:
            baseline_wape = float(np.mean([f["wape_pct"] for f in fold_stats[:-1]]))
            latest_wape = float(fold_stats[-1]["wape_pct"])
            delta_wape = round(latest_wape - baseline_wape, 2)
        else:
            baseline_wape = float(fold_stats[0]["wape_pct"])
            latest_wape = baseline_wape
            delta_wape = 0.0

        degraded = delta_wape > wape_degradation_threshold_pct
        if degraded:
            any_degraded = True

        model_reports.append(
            {
                "model_name": str(model_name),
                "prior_folds_mean_wape_pct": round(baseline_wape, 2),
                "latest_fold_wape_pct": round(latest_wape, 2),
                "wape_change_pct_pts": delta_wape,
                "degradation_alert": degraded,
                "fold_history": fold_stats,
            }
        )

    return {
        "status": "WARN" if any_degraded else "PASS",
        "wape_degradation_threshold_pct": wape_degradation_threshold_pct,
        "models": model_reports,
    }


def benchmark_latency_ms(fn: Callable[[], Any], n_runs: int = 5) -> dict[str, float]:
    """Measure mean and p95 execution latency in milliseconds for an inference/API callable."""
    timings: list[float] = []
    for _ in range(max(1, n_runs)):
        t0 = time.perf_counter()
        fn()
        timings.append((time.perf_counter() - t0) * 1000.0)
    arr = np.asarray(timings, dtype=float)
    return {
        "runs": int(len(arr)),
        "mean_ms": round(float(np.mean(arr)), 2),
        "p95_ms": round(float(np.percentile(arr, 95)), 2),
        "max_ms": round(float(np.max(arr)), 2),
    }


def build_monitoring_report(
    panel_df: pd.DataFrame,
    oof_df: pd.DataFrame,
    latency_benchmarks: dict[str, dict[str, float]] | None = None,
) -> dict[str, Any]:
    """Assemble full operational monitoring report for data quality, drift, and error tracking."""
    data_quality = check_input_data_quality(panel_df)
    data_drift = check_demand_data_drift(panel_df)
    degradation = check_forecast_error_degradation(oof_df)

    statuses = {data_quality["status"], data_drift["status"], degradation["status"]}
    overall = "FAIL" if "FAIL" in statuses else "WARN" if "WARN" in statuses else "PASS"

    return {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "overall_status": overall,
        "data_quality": data_quality,
        "data_drift": data_drift,
        "forecast_degradation": degradation,
        "latency_benchmarks": latency_benchmarks or {},
    }
