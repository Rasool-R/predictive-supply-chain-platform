"""Run walk-forward demand forecasting benchmarks, train final XGBoost model, and save report."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path

import joblib
import pandas as pd

from src.data_engineering.calendar_builder import build_calendar_dimension
from src.db.session import engine
from src.ml.forecasting.dataset import build_daily_demand_panel
from src.ml.forecasting.evaluation import run_walk_forward_backtest
from src.ml.forecasting.tree_models import GlobalTreeForecaster

MODEL_ARTIFACT_PATH = Path("models/forecasting/xgboost_demand_forecaster.joblib")
FORECAST_OUTPUT_PATH = Path("data/processed/xgboost_28d_forecasts.parquet")
OOF_OUTPUT_PATH = Path("data/processed/forecasting_oof_backtest.parquet")
REPORT_OUTPUT_PATH = Path("docs/11_demand_forecasting_baseline_report.md")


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


def generate_forward_forecasts(
    panel_df: pd.DataFrame,
    forecaster: GlobalTreeForecaster,
    horizon: int = 28,
) -> pd.DataFrame:
    """Generate multi-horizon forward demand predictions beyond the last observed date."""
    last_date = pd.to_datetime(panel_df["date"]).max().date()
    future_start = last_date + timedelta(days=1)
    future_end = last_date + timedelta(days=horizon)

    cal = build_calendar_dimension(start_date=future_start, end_date=future_end)
    cal = cal.rename(columns={"calendar_date": "date"})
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
    print("[1/4] Building contiguous daily demand panel from PostgreSQL...")
    panel = build_daily_demand_panel(engine, top_n_categories=12, include_total_marketplace=True)
    n_series = panel["series_id"].nunique()
    print(f"      Loaded {len(panel):,} daily rows across {n_series} series.")

    print("[2/4] Running 4-fold chronological walk-forward validation (horizon=28 days)...")
    backtest = run_walk_forward_backtest(
        panel_df=panel,
        horizon=28,
        n_folds=4,
        step_days=14,
        random_state=42,
    )

    print("[3/4] Fitting final XGBoost forecaster & calibrating 90% prediction intervals...")
    xgb_oof = backtest["oof_predictions"].loc[
        backtest["oof_predictions"]["model_name"] == "XGBoost"
    ]
    final_xgb = GlobalTreeForecaster(model_type="xgboost", random_state=42).fit(panel)
    final_xgb.calibrate_horizon_intervals(xgb_oof)

    forward_28d = generate_forward_forecasts(panel, final_xgb, horizon=28)

    MODEL_ARTIFACT_PATH.parent.mkdir(parents=True, exist_ok=True)
    FORECAST_OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(final_xgb, MODEL_ARTIFACT_PATH)
    forward_28d.to_parquet(FORECAST_OUTPUT_PATH, index=False)
    backtest["oof_predictions"].to_parquet(OOF_OUTPUT_PATH, index=False)

    print("[4/4] Writing evaluation report to docs/11_demand_forecasting_baseline_report.md...")
    top_features = final_xgb.get_feature_importance().head(12)
    forward_summary = (
        forward_28d.groupby("series_id", as_index=False)
        .agg(
            predicted_28d_units=("y_pred", "sum"),
            avg_daily_units=("y_pred", "mean"),
            lower_90_sum=("lower_90", "sum"),
            upper_90_sum=("upper_90", "sum"),
        )
        .sort_values("predicted_28d_units", ascending=False)
        .reset_index(drop=True)
    )

    report_lines = [
        "# Demand Forecasting Foundation & Walk-Forward Evaluation Report",
        "",
        "Chronological rolling-origin validation (`horizon = 28 days`, `4 folds`, `14-day step`) "
        "comparing statistical baselines against leakage-free Random Forest and XGBoost models.",
        "",
        f"- **Evaluated Cutoffs:** {', '.join(f'`{c}`' for c in backtest['cutoffs'])}",
        f"- **Series Evaluated:** `ALL_MARKETPLACE` + Top 12 Product Categories ({n_series} series)",
        "",
        "---",
        "",
        "## 1. Category-Level Multi-Horizon Benchmark (12 Top Categories)",
        "",
        _df_to_markdown(backtest["overall_category_summary"]),
        "",
        "---",
        "",
        "## 2. Total Marketplace Demand Benchmark (`ALL_MARKETPLACE`)",
        "",
        _df_to_markdown(backtest["marketplace_summary"]),
        "",
        "---",
        "",
        "## 3. Horizon-Specific Accuracy & Bias Breakdown (Categories)",
        "",
        _df_to_markdown(backtest["horizon_summary"]),
        "",
        "---",
        "",
        "## 4. Top 12 Most Important Causal Features (XGBoost)",
        "",
        _df_to_markdown(top_features),
        "",
        "---",
        "",
        "## 5. Next 28-Day Demand Forecast Summary (Origin: `2018-08-31`)",
        "",
        _df_to_markdown(forward_summary),
        "",
    ]

    REPORT_OUTPUT_PATH.write_text("\n".join(report_lines), encoding="utf-8")
    print(f"[OK] Saved model artifact : {MODEL_ARTIFACT_PATH}")
    print(f"[OK] Saved report         : {REPORT_OUTPUT_PATH}")


if __name__ == "__main__":
    main()
