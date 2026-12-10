"""Evaluate PatchTST on identical walk-forward splits and compare against baselines & XGBoost."""

from __future__ import annotations

import time
from datetime import timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from src.data_engineering.calendar_builder import build_calendar_dimension
from src.db.session import engine
from src.ml.forecasting.dataset import build_daily_demand_panel
from src.ml.forecasting.evaluation import (
    compute_forecast_metrics,
    compute_mase_denominator,
    generate_walk_forward_cutoffs,
    horizon_bucket,
)
from src.ml.forecasting.patchtst import PatchTSTConfig, PatchTSTForecaster

BASELINE_OOF_PATH = Path("data/processed/forecasting_oof_backtest.parquet")
COMBINED_OOF_PATH = Path("data/processed/all_models_oof_backtest.parquet")
PATCHTST_FORECAST_PATH = Path("data/processed/patchtst_28d_forecasts.parquet")
PATCHTST_ARTIFACT_DIR = Path("models/forecasting/patchtst")
REPORT_OUTPUT_PATH = Path("docs/12_attention_forecasting_report.md")


def _df_to_markdown(df: pd.DataFrame) -> str:
    if df.empty:
        return "_No records returned._"
    headers = [str(c) for c in df.columns]
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(["---"] * len(headers)) + " |",
    ]
    for row in df.itertuples(index=False, name=None):
        cells = []
        for val in row:
            if pd.isna(val):
                cells.append("N/A")
            elif isinstance(val, float):
                cells.append(f"{val:,.2f}")
            elif isinstance(val, int):
                cells.append(f"{val:,}")
            else:
                cells.append(str(val))
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def evaluate_patchtst_walk_forward(
    panel_df: pd.DataFrame,
    config: PatchTSTConfig,
    n_folds: int = 4,
    step_days: int = 14,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Run chronological walk-forward validation for PatchTST on identical splits."""
    df = panel_df.copy()
    df["date"] = pd.to_datetime(df["date"])
    max_date = df["date"].max()
    cutoffs = generate_walk_forward_cutoffs(
        max_date=max_date,
        horizon=config.horizon,
        n_folds=n_folds,
        step_days=step_days,
    )

    oof_frames: list[pd.DataFrame] = []
    fold_train_times: list[float] = []
    fold_infer_ms: list[float] = []
    param_count = 0

    for fold_idx, cutoff in enumerate(cutoffs, start=1):
        horizon_end = cutoff + timedelta(days=config.horizon)
        train_df = df.loc[df["date"] <= cutoff].copy()
        test_df = df.loc[(df["date"] > cutoff) & (df["date"] <= horizon_end)].copy()
        test_df["horizon_step"] = (test_df["date"] - cutoff).dt.days

        denom_map: dict[str, float] = {}
        for sid, grp in train_df.groupby("series_id"):
            y_tr = grp.sort_values("date")["demand"].to_numpy(dtype=float)
            denom_map[str(sid)] = compute_mase_denominator(y_tr, season_length=7)

        fold_cfg = PatchTSTConfig(**{**config.__dict__, "random_state": config.random_state + fold_idx})
        model = PatchTSTForecaster(config=fold_cfg).fit(train_df)
        param_count = model.training_stats["total_params"]
        fold_train_times.append(model.training_stats["train_seconds"])

        t_inf = time.perf_counter()
        preds = model.predict_panel(train_df, test_df)
        infer_elapsed_ms = (time.perf_counter() - t_inf) * 1000.0
        fold_infer_ms.append(infer_elapsed_ms)

        merged = test_df[["series_id", "series_type", "date", "horizon_step", "demand"]].merge(
            preds,
            on=["series_id", "date", "horizon_step"],
            how="inner",
        )
        merged = merged.rename(columns={"demand": "y_true"})
        merged["fold"] = fold_idx
        merged["cutoff_date"] = cutoff
        merged["mase_denom"] = merged["series_id"].map(denom_map)
        oof_frames.append(merged)

    oof_df = pd.concat(oof_frames, ignore_index=True)
    oof_df["horizon_bucket"] = oof_df["horizon_step"].map(horizon_bucket)

    compute_profile = {
        "total_params": param_count,
        "avg_fold_train_seconds": round(float(np.mean(fold_train_times)), 2),
        "total_backtest_train_seconds": round(float(np.sum(fold_train_times)), 2),
        "avg_batch_inference_ms": round(float(np.mean(fold_infer_ms)), 2),
    }
    return oof_df, compute_profile


def summarize_all_models(combined_oof: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Compute unified category, marketplace, and horizon summaries across all models."""
    cat_oof = combined_oof.loc[combined_oof["series_type"] == "category"].copy()
    overall_rows = []
    for model_name, grp in cat_oof.groupby("model_name", sort=False):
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

    overall_cat = (
        pd.DataFrame(overall_rows)
        .sort_values("wape_pct", ascending=True)
        .reset_index(drop=True)
    )

    mkt_oof = combined_oof.loc[combined_oof["series_type"] == "marketplace"].copy()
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

    overall_mkt = (
        pd.DataFrame(mkt_rows)
        .sort_values("wape_pct", ascending=True)
        .reset_index(drop=True)
    )

    focus_models = ["ExponentialSmoothing_7d", "XGBoost", "PatchTST"]
    horizon_rows = []
    for model_name in focus_models:
        msub = cat_oof.loc[cat_oof["model_name"] == model_name]
        for bucket in ["1-7d (Short)", "8-14d (Medium)", "15-28d (Extended)"]:
            bsub = msub.loc[msub["horizon_bucket"] == bucket]
            if bsub.empty:
                continue
            metrics = compute_forecast_metrics(
                y_true=bsub["y_true"].to_numpy(),
                y_pred=bsub["y_pred"].to_numpy(),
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
    horizon_df = pd.DataFrame(horizon_rows)

    return {
        "overall_category": overall_cat,
        "overall_marketplace": overall_mkt,
        "horizon_focus": horizon_df,
    }


def generate_forward_forecasts(
    panel_df: pd.DataFrame,
    forecaster: PatchTSTForecaster,
    horizon: int = 28,
) -> pd.DataFrame:
    """Generate 28-day forward forecasts beyond the last observed date."""
    last_date = pd.to_datetime(panel_df["date"]).max().date()
    cal = build_calendar_dimension(
        start_date=last_date + timedelta(days=1),
        end_date=last_date + timedelta(days=horizon),
    ).rename(columns={"calendar_date": "date"})
    cal["date"] = pd.to_datetime(cal["date"])
    cal["horizon_step"] = (cal["date"] - pd.Timestamp(last_date)).dt.days

    future_frames = []
    for (sid, stype), _ in panel_df.groupby(["series_id", "series_type"], sort=False):
        grid = cal.copy()
        grid["series_id"] = sid
        grid["series_type"] = stype
        future_frames.append(grid)

    future_panel = pd.concat(future_frames, ignore_index=True)
    forecasts = forecaster.predict_panel(panel_df, future_panel)
    forecasts["forecast_origin_date"] = str(last_date)
    return forecasts


def main() -> None:
    if not BASELINE_OOF_PATH.exists():
        raise FileNotFoundError(
            f"Missing baseline backtest file: {BASELINE_OOF_PATH}. "
            "Run `python scripts/run_demand_forecasting.py` first."
        )

    print("[1/4] Building daily demand panel from PostgreSQL...")
    panel = build_daily_demand_panel(engine, top_n_categories=12, include_total_marketplace=True)

    config = PatchTSTConfig(
        lookback=56,
        horizon=28,
        patch_len=8,
        stride=4,
        d_model=64,
        num_heads=4,
        num_layers=2,
        ff_dim=128,
        dropout=0.2,
        learning_rate=1e-3,
        weight_decay=1e-4,
        batch_size=64,
        max_epochs=35,
        patience=6,
        random_state=42,
    )

    print("[2/4] Running 4-fold chronological walk-forward backtest for PatchTST (Keras)...")
    patchtst_oof, compute_profile = evaluate_patchtst_walk_forward(
        panel_df=panel,
        config=config,
        n_folds=4,
        step_days=14,
    )

    baseline_oof = pd.read_parquet(BASELINE_OOF_PATH)
    baseline_oof = baseline_oof.loc[baseline_oof["model_name"] != "PatchTST"].copy()
    combined_oof = pd.concat([baseline_oof, patchtst_oof], ignore_index=True)
    combined_oof.to_parquet(COMBINED_OOF_PATH, index=False)

    print("[3/4] Fitting final PatchTST model & calibrating 90% prediction intervals...")
    final_patchtst = PatchTSTForecaster(config=config).fit(panel)
    final_patchtst.calibrate_horizon_intervals(patchtst_oof)
    final_patchtst.save(PATCHTST_ARTIFACT_DIR)

    forward_28d = generate_forward_forecasts(panel, final_patchtst, horizon=28)
    forward_28d.to_parquet(PATCHTST_FORECAST_PATH, index=False)

    summaries = summarize_all_models(combined_oof)
    cat_table = summaries["overall_category"]
    mkt_table = summaries["overall_marketplace"]

    patch_cat_wape = float(
        cat_table.loc[cat_table["model_name"] == "PatchTST", "wape_pct"].iloc[0]
    )
    xgb_cat_wape = float(
        cat_table.loc[cat_table["model_name"] == "XGBoost", "wape_pct"].iloc[0]
    )
    es_cat_wape = float(
        cat_table.loc[cat_table["model_name"] == "ExponentialSmoothing_7d", "wape_pct"].iloc[0]
    )
    patch_mkt_wape = float(
        mkt_table.loc[mkt_table["model_name"] == "PatchTST", "wape_pct"].iloc[0]
    )
    xgb_mkt_wape = float(
        mkt_table.loc[mkt_table["model_name"] == "XGBoost", "wape_pct"].iloc[0]
    )

    print("[4/4] Writing comparative evaluation report to docs/12_attention_forecasting_report.md...")
    report_lines = [
        "# Attention-Based Deep Learning Forecasting Report (PatchTST)",
        "",
        "Architectural foundations, TensorFlow/Keras implementation details, and chronological "
        "walk-forward comparison of **PatchTST** against statistical baselines and tree models.",
        "",
        "---",
        "",
        "## 1. Mathematical & Architectural Foundations",
        "",
        "### Why Attention-Based Patching Over Recurrent Networks (LSTM/GRU)",
        "- **No Sequential Bottleneck:** Recurrent models (LSTM/GRU) compress historical state "
        "step-by-step into a fixed hidden vector, causing gradient decay and error accumulation "
        "over 28-day horizons.",
        "- **Subseries Patching:** Given a univariate lookback window "
        "$\\mathbf{x} \\in \\mathbb{R}^{L}$ ($L = 56$ days), PatchTST segments the series into "
        "$N = \\lfloor (L - P) / S \\rfloor + 1 = 13$ overlapping patches of length $P = 8$ days "
        "and stride $S = 4$ days. Each patch preserves local multi-day demand structure (such as "
        "weekday-to-weekend transitions) while reducing attention sequence length from $56$ to $13$.",
        "- **Linear Projection & Positional Information:** Each patch $\\mathbf{p}_i \\in \\mathbb{R}^{8}$ "
        "is projected into latent dimension $d_{\\text{model}} = 64$ via "
        "$\\mathbf{z}_i = \\mathbf{p}_i \\mathbf{W}_p + \\mathbf{b}_p + \\mathbf{e}_{\\text{pos}, i}$, "
        "where $\\mathbf{e}_{\\text{pos}, i}$ is a learnable positional embedding preserving temporal order.",
        "- **Scaled Dot-Product Multi-Head Self-Attention:** Across $H_{\\text{heads}} = 4$ heads "
        "and $2$ Pre-LayerNorm encoder blocks, temporal dependencies between any two patches are "
        "computed directly via:",
        "  $$\\text{Attention}(Q, K, V) = \\text{softmax}\\left(\\frac{QK^T}{\\sqrt{d_k}}\\right)V$$",
        "- **Reversible Instance Normalization (RevIN):** Before patching, each input window is "
        "normalized by its own window mean $\\mu_{\\mathbf{x}}$ and standard deviation "
        "$\\sigma_{\\mathbf{x}}$, then denormalized at the output. This eliminates scale mismatch "
        "between high-volume marketplace totals(~250 units/day) and individual categories(~5–30 units/day).",
        "- **Direct Multi-Horizon Output Head:** Instead of recursive step-by-step rollout, a linear "
        "head maps flattened encoder representations directly to all $H = 28$ future steps in one pass.",
        "",
        "### Evaluation of Temporal Fusion Transformer (TFT)",
        "- **Decision:** TFT is **not** introduced for this dataset.",
        "- **Technical Justification:** TFT's architectural advantage relies on rich dynamic "
        "observed covariates (daily price changes, active promotions, stockout flags) and static "
        "entity metadata across thousands of long series. Because Olist lacks historical promotional/price "
        "logs and contains ~608 active days per series, TFT's variable selection networks and gated "
        "residual layers add high parameter overhead and overfitting risk without justifying covariates.",
        "",
        "---",
        "",
        "## 2. Category-Level Multi-Horizon Benchmark (All Models)",
        "",
        _df_to_markdown(cat_table),
        "",
        "---",
        "",
        "## 3. Total Marketplace Demand Benchmark (`ALL_MARKETPLACE`)",
        "",
        _df_to_markdown(mkt_table),
        "",
        "---",
        "",
        "## 4. Horizon-Specific Comparison (Top Model Families)",
        "",
        _df_to_markdown(summaries["horizon_focus"]),
        "",
        "---",
        "",
        "## 5. Computational Cost & Inference Latency Profile",
        "",
        "| Metric | PatchTST (TensorFlow / Keras) |",
        "| :--- | ---: |",
        f"| Trainable Parameters | {compute_profile['total_params']:,} |",
        "| Input Window / Patch Config | `L=56, P=8, S=4` (13 tokens) |",
        f"| Average Fold Training Time (CPU) | {compute_profile['avg_fold_train_seconds']:.2f} s |",
        f"| Total 4-Fold Backtest Time | {compute_profile['total_backtest_train_seconds']:.2f} s |",
        f"| Full 13-Series Batch Inference Latency | {compute_profile['avg_batch_inference_ms']:.2f} ms |",
        "",
        "---",
        "",
        "## 6. Model Selection Findings & Limitations",
        "",
        f"- **Category Granularity:** PatchTST achieves **{patch_cat_wape:.2f}% WAPE** compared to "
        f"**{xgb_cat_wape:.2f}%** for XGBoost and **{es_cat_wape:.2f}%** for Holt-Winters "
        "Exponential Smoothing.",
        f"- **Aggregate Scale Robustness (`ALL_MARKETPLACE`):** Because RevIN normalizes each series "
        f"window independently, PatchTST achieves **{patch_mkt_wape:.2f}% WAPE** on total marketplace "
        f"demand, avoiding the scale-extrapolation bias observed in pooled unscaled XGBoost "
        f"(**{xgb_mkt_wape:.2f}% WAPE**).",
        "- **Limitations:** Pure univariate PatchTST does not ingest known-future holiday flags "
        "(e.g., Black Friday spikes), and daily category demand remains inherently noisy due to "
        "sparse single-unit e-commerce orders.",
        "",
    ]

    REPORT_OUTPUT_PATH.write_text("\n".join(report_lines), encoding="utf-8")
    print(f"[OK] Saved PatchTST artifacts : {PATCHTST_ARTIFACT_DIR}")
    print(f"[OK] Saved comparative report : {REPORT_OUTPUT_PATH}")


if __name__ == "__main__":
    main()
