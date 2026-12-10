"""Run statistical and Isolation Forest anomaly detection, evaluate false positives, save report."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from src.db.session import engine
from src.ml.anomaly.detectors import (
    detect_demand_anomalies,
    detect_inventory_movement_anomalies,
    detect_order_anomalies,
    evaluate_false_positive_sensitivity,
)
from src.ml.forecasting.dataset import build_daily_demand_panel

ANOMALY_SUMMARY_JSON = Path("data/processed/anomalies_summary.json")
DEMAND_ANOMALIES_PARQUET = Path("data/processed/demand_anomalies.parquet")
ORDER_ANOMALIES_PARQUET = Path("data/processed/order_anomalies.parquet")
INVENTORY_ANOMALIES_PARQUET = Path("data/processed/inventory_anomalies.parquet")
REPORT_OUTPUT_PATH = Path("docs/14_anomaly_detection_report.md")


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


def main() -> None:
    print("[1/4] Detecting demand spikes & drops via causal rolling Z-score + IQR...")
    panel = build_daily_demand_panel(engine, top_n_categories=12, include_total_marketplace=True)
    demand_anoms = detect_demand_anomalies(panel, z_threshold=3.0, rolling_window=28)
    fp_sensitivity = evaluate_false_positive_sensitivity(panel, thresholds=(2.5, 3.0, 3.5, 4.0))

    print("[2/4] Detecting abnormal order patterns via multivariate Isolation Forest...")
    order_anoms, total_orders = detect_order_anomalies(engine, contamination=0.01, random_state=42)

    print("[3/4] Detecting abrupt stock movements in isolated synthetic inventory snapshots...")
    inv_anoms = detect_inventory_movement_anomalies(engine, z_threshold=2.8, min_abs_delta=8)

    DEMAND_ANOMALIES_PARQUET.parent.mkdir(parents=True, exist_ok=True)
    demand_anoms.to_parquet(DEMAND_ANOMALIES_PARQUET, index=False)
    order_anoms.to_parquet(ORDER_ANOMALIES_PARQUET, index=False)
    inv_anoms.to_parquet(INVENTORY_ANOMALIES_PARQUET, index=False)

    known_event_cnt = int(demand_anoms["known_calendar_event"].sum()) if not demand_anoms.empty else 0
    order_driver_summary = (
        order_anoms.groupby("primary_driver", as_index=False)
        .agg(
            flagged_orders=("order_id", "count"),
            avg_order_revenue=("order_revenue", "mean"),
            avg_item_count=("item_count", "mean"),
            avg_lead_time_days=("delivery_lead_time_days", "mean"),
        )
        .sort_values("flagged_orders", ascending=False)
        .reset_index(drop=True)
        if not order_anoms.empty
        else pd.DataFrame()
    )
    if not order_driver_summary.empty:
        for col in ("avg_order_revenue", "avg_item_count", "avg_lead_time_days"):
            order_driver_summary[col] = order_driver_summary[col].round(2)

    chronology_overlap = (
        int(order_anoms["has_chronology_anomaly"].sum()) if not order_anoms.empty else 0
    )

    summary_payload = {
        "governance_policy": (
            "All detected anomalies are investigation triggers, not confirmed fraud or failures."
        ),
        "demand_anomalies": {
            "total_alerts": int(len(demand_anoms)),
            "high_severity": int((demand_anoms["severity"] == "HIGH").sum())
            if not demand_anoms.empty
            else 0,
            "known_calendar_event_alerts": known_event_cnt,
            "data_provenance": "observed_real",
        },
        "order_anomalies": {
            "evaluated_orders": total_orders,
            "total_alerts": int(len(order_anoms)),
            "flag_rate_pct": round(len(order_anoms) / total_orders * 100.0, 2)
            if total_orders > 0
            else 0.0,
            "chronology_anomaly_overlap": chronology_overlap,
            "data_provenance": "observed_real",
        },
        "inventory_movement_anomalies": {
            "total_alerts": int(len(inv_anoms)),
            "abrupt_depletions": int((inv_anoms["anomaly_type"] == "abrupt_stock_depletion").sum())
            if not inv_anoms.empty
            else 0,
            "abrupt_replenishment_jumps": int(
                (inv_anoms["anomaly_type"] == "abrupt_stock_replenishment_jump").sum()
            )
            if not inv_anoms.empty
            else 0,
            "data_provenance": "synthetic_simulation",
        },
    }
    ANOMALY_SUMMARY_JSON.write_text(json.dumps(summary_payload, indent=2), encoding="utf-8")

    print("[4/4] Writing report to docs/14_anomaly_detection_report.md...")
    top_demand_display = demand_anoms.head(12).copy()
    if not top_demand_display.empty:
        top_demand_display["date"] = top_demand_display["date"].dt.strftime("%Y-%m-%d")

    top_orders_display = order_anoms.head(10)
    top_inv_display = inv_anoms.head(10)

    report_lines = [
        "# Anomaly Detection & False-Positive Evaluation Report",
        "",
        "Unsupervised monitoring across three operational domains: **daily demand shifts** "
        "(causal rolling Z-score + IQR), **abnormal order patterns** (multivariate Isolation "
        "Forest), and **abrupt inventory movements** (robust MAD Z-score on isolated synthetic "
        "snapshots).",
        "",
        "> **Operational Governance:** Statistical anomalies are surfaced strictly as "
        "**investigation triggers** (`investigation_trigger`). Because ground-truth fraud/incident "
        "labels do not exist in Olist, alerts require human or business-rule triage and are never "
        "classified automatically as confirmed operational failures.",
        "",
        "---",
        "",
        "## 1. Detection Overview",
        "",
        "| Domain | Method | Provenance | Total Alerts | High Severity |",
        "| :--- | :--- | :--- | ---: | ---: |",
        f"| Daily Demand Shifts | Causal Rolling Z-Score + IQR (`z>=3.0`) | `observed_real` "
        f"| {len(demand_anoms):,} | {summary_payload['demand_anomalies']['high_severity']:,} |",
        f"| Order Patterns | Isolation Forest (`contamination=0.01`) | `observed_real` "
        f"| {len(order_anoms):,} "
        f"| {int((order_anoms['severity'] == 'HIGH').sum()) if not order_anoms.empty else 0:,} |",
        f"| Inventory Movements | Robust MAD Z-Score (`z>=2.8, |delta|>=8`) "
        f"| `synthetic_simulation` | {len(inv_anoms):,} "
        f"| {int((inv_anoms['severity'] == 'HIGH').sum()) if not inv_anoms.empty else 0:,} |",
        "",
        "---",
        "",
        "## 2. False-Positive & Threshold Sensitivity Analysis (Daily Demand)",
        "",
        "Evaluating alert volume and overlap with known calendar events (Brazilian national "
        "holidays and the Black Friday promotional window) helps quantify expected benign spikes:",
        "",
        _df_to_markdown(fp_sensitivity),
        "",
        "### Top 12 Daily Demand Investigation Triggers (`z >= 3.0`)",
        _df_to_markdown(
            top_demand_display[
                [
                    "date",
                    "series_id",
                    "demand",
                    "expected_baseline",
                    "z_score",
                    "anomaly_type",
                    "severity",
                    "triage_context",
                ]
            ]
            if not top_demand_display.empty
            else top_demand_display
        ),
        "",
        "---",
        "",
        "## 3. Multivariate Order Pattern Anomalies (Isolation Forest)",
        "",
        f"- **Evaluated Orders:** {total_orders:,}",
        f"- **Flagged Investigation Triggers:** {len(order_anoms):,} "
        f"({summary_payload['order_anomalies']['flag_rate_pct']:.2f}%)",
        f"- **Overlap with Flagged Chronology Anomalies:** {chronology_overlap:,}",
        "",
        "### Primary Feature Drivers Behind Flagged Orders",
        _df_to_markdown(order_driver_summary),
        "",
        "### Top 10 Highest-Score Order Investigation Triggers",
        _df_to_markdown(
            top_orders_display[
                [
                    "order_id",
                    "order_date",
                    "customer_state",
                    "order_revenue",
                    "total_freight",
                    "item_count",
                    "delivery_lead_time_days",
                    "anomaly_score",
                    "primary_driver",
                    "severity",
                ]
            ]
            if not top_orders_display.empty
            else top_orders_display
        ),
        "",
        "---",
        "",
        "## 4. Inventory Movement Anomalies (`synthetic_simulation`)",
        "",
        _df_to_markdown(
            top_inv_display[
                [
                    "snapshot_date",
                    "product_id",
                    "category",
                    "prev_on_hand",
                    "on_hand_qty",
                    "stock_delta",
                    "robust_z",
                    "anomaly_type",
                    "severity",
                ]
            ]
            if not top_inv_display.empty
            else top_inv_display
        ),
        "",
    ]

    REPORT_OUTPUT_PATH.write_text("\n".join(report_lines), encoding="utf-8")
    print(f"[OK] Saved anomaly summary : {ANOMALY_SUMMARY_JSON}")
    print(f"[OK] Saved report          : {REPORT_OUTPUT_PATH}")


if __name__ == "__main__":
    main()
