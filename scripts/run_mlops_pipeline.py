"""Log forecasting experiments to MLflow, register champion model, and run monitoring checks."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from src.config.settings import get_settings
from src.db.session import engine
from src.ml.forecasting.dataset import build_daily_demand_panel
from src.ml.forecasting.evaluation import compute_forecast_metrics
from src.ml.forecasting.patchtst import PatchTSTConfig
from src.ml.mlops.monitoring import benchmark_latency_ms, build_monitoring_report
from src.ml.mlops.tracking import (
    compute_dataset_fingerprint,
    configure_mlflow,
    log_model_experiment_run,
    register_champion_model,
)

COMBINED_OOF_PATH = Path("data/processed/all_models_oof_backtest.parquet")
XGBOOST_ARTIFACT = Path("models/forecasting/xgboost_demand_forecaster.joblib")
PATCHTST_ARTIFACT_DIR = Path("models/forecasting/patchtst")
MONITORING_OUTPUT_PATH = Path("data/processed/monitoring_report.json")
REGISTERED_MODEL_NAME = "supply_chain_demand_forecaster"


def _summarize_model_metrics(oof_df: pd.DataFrame, model_name: str) -> dict[str, float]:
    cat_grp = oof_df.loc[
        (oof_df["series_type"] == "category") & (oof_df["model_name"] == model_name)
    ]
    mkt_grp = oof_df.loc[
        (oof_df["series_type"] == "marketplace") & (oof_df["model_name"] == model_name)
    ]

    metrics: dict[str, float] = {}
    if not cat_grp.empty:
        has_int = cat_grp["lower_90"].notna().all()
        cm = compute_forecast_metrics(
            y_true=cat_grp["y_true"].to_numpy(),
            y_pred=cat_grp["y_pred"].to_numpy(),
            lower=cat_grp["lower_90"].to_numpy() if has_int else None,
            upper=cat_grp["upper_90"].to_numpy() if has_int else None,
        )
        per_series_mase = []
        for _, sgrp in cat_grp.groupby("series_id"):
            denom = float(sgrp["mase_denom"].iloc[0])
            per_series_mase.append(
                float(np.mean(np.abs(sgrp["y_true"] - sgrp["y_pred"]))) / denom
            )
        metrics["category_mae"] = cm["mae"]
        metrics["category_rmse"] = cm["rmse"]
        metrics["category_wape_pct"] = cm["wape_pct"]
        metrics["category_mase"] = round(float(np.mean(per_series_mase)), 4)
        metrics["category_bias_pct"] = cm["bias_pct"]
        if not pd.isna(cm["picp_90_pct"]):
            metrics["category_picp_90_pct"] = cm["picp_90_pct"]

    if not mkt_grp.empty:
        mm = compute_forecast_metrics(
            y_true=mkt_grp["y_true"].to_numpy(),
            y_pred=mkt_grp["y_pred"].to_numpy(),
            mase_denom=float(mkt_grp["mase_denom"].iloc[0]),
        )
        metrics["marketplace_wape_pct"] = mm["wape_pct"]
        metrics["marketplace_mae"] = mm["mae"]
        metrics["marketplace_bias_pct"] = mm["bias_pct"]

    return metrics


def main() -> None:
    settings = get_settings()
    if not COMBINED_OOF_PATH.exists():
        raise FileNotFoundError(
            f"Missing {COMBINED_OOF_PATH}. Run baseline and PatchTST forecasting pipelines first."
        )

    print("[1/4] Computing dataset fingerprint and configuring MLflow tracking...")
    panel = build_daily_demand_panel(engine, top_n_categories=12, include_total_marketplace=True)
    fingerprint = compute_dataset_fingerprint(panel)
    oof_df = pd.read_parquet(COMBINED_OOF_PATH)

    exp_id = configure_mlflow(
        tracking_uri=settings.mlflow_tracking_uri,
        experiment_name=settings.mlflow_experiment_name,
    )
    print(f"      MLflow URI: {settings.mlflow_tracking_uri} (experiment_id={exp_id})")
    print(f"      Dataset SHA-256: {fingerprint['sha256_prefix']} ({fingerprint['rows']:,} rows)")

    print("[2/4] Logging reproducible forecasting model runs and artifacts to MLflow...")
    model_specs: list[tuple[str, str, dict[str, Any], list[Path], str | None]] = [
        ("Naive", "statistical_baseline", {"horizon": 28, "folds": 4}, [], None),
        (
            "SeasonalNaive_7d",
            "statistical_baseline",
            {"season_length": 7, "horizon": 28, "folds": 4},
            [],
            None,
        ),
        (
            "MovingAverage_14d",
            "statistical_baseline",
            {"window": 14, "horizon": 28, "folds": 4},
            [],
            None,
        ),
        (
            "ExponentialSmoothing_7d",
            "statistical_baseline",
            {"seasonal": "add", "seasonal_periods": 7, "horizon": 28, "folds": 4},
            [],
            None,
        ),
        (
            "RandomForest",
            "tree_ensemble",
            {"n_estimators": 200, "max_depth": 12, "min_samples_leaf": 5, "horizon": 28},
            [],
            None,
        ),
        (
            "XGBoost",
            "gradient_boosting",
            {
                "n_estimators": 300,
                "max_depth": 5,
                "learning_rate": 0.04,
                "horizon": 28,
            },
            [XGBOOST_ARTIFACT] if XGBOOST_ARTIFACT.exists() else [],
            XGBOOST_ARTIFACT.name if XGBOOST_ARTIFACT.exists() else None,
        ),
        (
            "PatchTST",
            "attention_transformer_keras",
            PatchTSTConfig().__dict__,
            [PATCHTST_ARTIFACT_DIR] if PATCHTST_ARTIFACT_DIR.exists() else [],
            PATCHTST_ARTIFACT_DIR.name if PATCHTST_ARTIFACT_DIR.exists() else None,
        ),
    ]

    logged_runs: dict[str, str] = {}
    deployable_candidates: list[dict[str, Any]] = []

    for model_name, family, params, artifacts, registry_subpath in model_specs:
        if model_name not in set(oof_df["model_name"].unique()):
            continue
        metrics = _summarize_model_metrics(oof_df, model_name)
        run_id = log_model_experiment_run(
            run_name=f"walk_forward_{model_name}",
            model_family=family,
            params=params,
            metrics=metrics,
            dataset_fingerprint=fingerprint,
            artifact_paths=artifacts,
        )
        logged_runs[model_name] = run_id
        cat_wape = float(metrics.get("category_wape_pct", 999.0))
        print(
            f"      Logged {model_name:<24} | run_id={run_id[:8]} | "
            f"cat_wape={cat_wape:.2f}%"
        )
        if registry_subpath is not None:
            deployable_candidates.append(
                {
                    "model_name": model_name,
                    "model_family": family,
                    "run_id": run_id,
                    "artifact_subpath": registry_subpath,
                    "category_wape_pct": cat_wape,
                }
            )

    print("[3/4] Registering lowest-WAPE deployable model in MLflow Model Registry...")
    registry_info: dict[str, Any] | None = None
    if deployable_candidates:
        champion = min(deployable_candidates, key=lambda c: c["category_wape_pct"])
        registry_info = register_champion_model(
            run_id=champion["run_id"],
            artifact_subpath=champion["artifact_subpath"],
            registered_model_name=REGISTERED_MODEL_NAME,
            model_name=champion["model_name"],
            model_family=champion["model_family"],
            category_wape_pct=champion["category_wape_pct"],
            dataset_fingerprint=fingerprint,
            alias="champion",
        )
        print(
            f"      Registered {registry_info['registered_model_name']} "
            f"v{registry_info['version']} (@{registry_info['alias']}) -> "
            f"{registry_info['model_name']} (WAPE={registry_info['category_wape_pct']:.2f}%)"
        )

    print("[4/4] Running data quality, PSI drift, degradation, and latency monitoring checks...")
    latency = {
        "parquet_forecast_read": benchmark_latency_ms(
            lambda: pd.read_parquet("data/processed/patchtst_28d_forecasts.parquet"),
            n_runs=5,
        ),
        "database_panel_extract": benchmark_latency_ms(
            lambda: build_daily_demand_panel(engine, top_n_categories=12),
            n_runs=3,
        ),
    }
    monitoring_report = build_monitoring_report(
        panel_df=panel,
        oof_df=oof_df,
        latency_benchmarks=latency,
    )
    monitoring_report["mlflow_runs"] = logged_runs
    monitoring_report["model_registry"] = registry_info
    monitoring_report["dataset_fingerprint"] = fingerprint

    MONITORING_OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    MONITORING_OUTPUT_PATH.write_text(json.dumps(monitoring_report, indent=2), encoding="utf-8")
    print(
        f"[OK] Monitoring report written to {MONITORING_OUTPUT_PATH} "
        f"(overall_status={monitoring_report['overall_status']})"
    )


if __name__ == "__main__":
    main()
