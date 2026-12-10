"""Populate synthetic inventory layer, evaluate suppliers & inventory risk, and save report."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from src.analytics.inventory import compute_inventory_intelligence
from src.analytics.supply_chain import (
    get_supplier_performance,
    get_supply_chain_risk_summary,
)
from src.analytics.synthetic_inventory import populate_synthetic_inventory_in_postgres
from src.db.session import engine

RECOMMENDATIONS_JSON_PATH = Path("data/processed/inventory_recommendations.json")
SKU_RISK_PARQUET_PATH = Path("data/processed/inventory_sku_risk.parquet")
REPORT_OUTPUT_PATH = Path("docs/13_inventory_supply_chain_report.md")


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
    print("[1/4] Populating isolated synthetic inventory & PO tables in PostgreSQL...")
    syn_counts = populate_synthetic_inventory_in_postgres(
        engine=engine,
        top_n_products=100,
        window_days=30,
        random_state=42,
    )
    print(
        f"      Loaded {syn_counts['synthetic_inventory_snapshots']:,} snapshots and "
        f"{syn_counts['synthetic_purchase_orders']:,} synthetic POs."
    )

    print("[2/4] Evaluating real observed supplier delivery performance & risk...")
    sc_summary = get_supply_chain_risk_summary(engine, min_delivered_orders=20)
    suppliers_df = get_supplier_performance(engine, min_delivered_orders=20)
    high_risk_suppliers = (
        suppliers_df.loc[suppliers_df["risk_tier"] == "HIGH"]
        .sort_values(["risk_score", "delivered_orders"], ascending=[False, False])
        .head(10)
    )
    top_reliable_suppliers = (
        suppliers_df.sort_values(["delivered_orders", "otd_rate_pct"], ascending=[False, False])
        .head(10)
    )

    print("[3/4] Running explainable inventory risk & purchasing recommendation engine...")
    inv_intel = compute_inventory_intelligence(engine)
    ov = inv_intel["overview"]
    sku_df = inv_intel["sku_table"]
    recs = inv_intel["recommendations"]

    RECOMMENDATIONS_JSON_PATH.parent.mkdir(parents=True, exist_ok=True)
    RECOMMENDATIONS_JSON_PATH.write_text(json.dumps(recs, indent=2), encoding="utf-8")
    sku_df.to_parquet(SKU_RISK_PARQUET_PATH, index=False)

    top_stockout = (
        sku_df.loc[sku_df["recommended_action"] == "REORDER"]
        .sort_values(["stockout_risk", "recommended_order_qty"], ascending=[True, False])
        .head(10)
    )
    top_overstock = (
        sku_df.loc[sku_df["overstock_risk"] == "HIGH"]
        .sort_values("days_of_supply", ascending=False)
        .head(10)
    )

    sample_rec = next((r for r in recs if r["recommended_action"] == "REORDER"), recs[0])

    print("[4/4] Writing report to docs/13_inventory_supply_chain_report.md...")
    report_lines = [
        "# Inventory & Supply Chain Intelligence Report",
        "",
        "Combines **observed real seller fulfillment metrics** (`observed_real`), "
        "multi-horizon demand forecasts, and **isolated synthetic warehouse stock snapshots** "
        "(`synthetic_simulation`) into transparent, explainable inventory decisions.",
        "",
        "> **Data Provenance Notice:** Supplier lead times, delivery delays, and On-Time Delivery "
        "(OTD) rates are computed directly from real Olist orders. Because Olist lacks warehouse "
        "stock ledgers, on-hand stock and purchase order quantities are generated inside isolated "
        "`synthetic_*` tables and explicitly tagged `synthetic_simulation`.",
        "",
        "---",
        "",
        "## 1. Supplier Network Performance Summary (`observed_real`)",
        "",
        "| Metric | Observed Value |",
        "| :--- | ---: |",
        f"| Evaluated Active Suppliers (>= 20 Delivered Orders) "
        f"| {sc_summary['evaluated_suppliers']:,} |",
        f"| Total Delivered Orders Covered | {sc_summary['total_delivered_orders']:,} |",
        f"| Order-Weighted On-Time Delivery (OTD) Rate (%) "
        f"| {sc_summary['weighted_otd_rate_pct']:.2f}% |",
        f"| Order-Weighted Mean Lead Time (Days) | {sc_summary['avg_lead_time_days']:.2f} |",
        f"| Order-Weighted Lead Time Std Dev (Days) | {sc_summary['avg_lead_time_std_days']:.2f} |",
        f"| High-Risk Suppliers | {sc_summary['high_risk_suppliers']:,} |",
        f"| Medium-Risk Suppliers | {sc_summary['medium_risk_suppliers']:,} |",
        f"| Low-Risk Suppliers | {sc_summary['low_risk_suppliers']:,} |",
        "",
        "### Top 10 Highest-Volume Suppliers",
        _df_to_markdown(
            top_reliable_suppliers[
                [
                    "seller_id",
                    "seller_state",
                    "delivered_orders",
                    "avg_lead_time_days",
                    "std_lead_time_days",
                    "otd_rate_pct",
                    "risk_tier",
                ]
            ]
        ),
        "",
        "### Top 10 Highest-Risk Suppliers",
        _df_to_markdown(
            high_risk_suppliers[
                [
                    "seller_id",
                    "seller_state",
                    "delivered_orders",
                    "avg_lead_time_days",
                    "std_lead_time_days",
                    "otd_rate_pct",
                    "risk_score",
                    "risk_tier",
                ]
            ]
        ),
        "",
        "---",
        "",
        "## 2. Inventory Risk & Planning Overview (`synthetic_simulation` + Forecasts)",
        "",
        "| Metric | Value |",
        "| :--- | ---: |",
        f"| Evaluation Snapshot Date | `{ov['evaluation_date']}` |",
        f"| Tracked High-Velocity SKUs | {ov['tracked_skus']:,} |",
        f"| Demand Forecast Source | `{ov['forecast_model_source']}` |",
        f"| Total On-Hand Units (Simulated) | {ov['total_on_hand_units']:,} |",
        f"| Total Incoming Units (Simulated POs) | {ov['total_incoming_units']:,} |",
        f"| Average Days of Supply | {ov['avg_days_of_supply']:.2f} |",
        f"| Average DIO (Days) | {ov['avg_dio_days']:.2f} |",
        f"| Average Annualized Unit Turnover | {ov['avg_annualized_turnover']:.2f}x |",
        f"| Average 30-Day Stockout Rate (%) | {ov['avg_stockout_rate_30d_pct']:.2f}% |",
        f"| High Stockout Risk SKUs | {ov['high_stockout_risk_skus']:,} |",
        f"| Medium Stockout Risk SKUs | {ov['medium_stockout_risk_skus']:,} |",
        f"| High Overstock Risk SKUs | {ov['high_overstock_risk_skus']:,} |",
        f"| `REORDER` Recommendations | {ov['reorder_recommendations']:,} |",
        f"| `REDUCE_ORDER` Recommendations | {ov['reduce_order_recommendations']:,} |",
        f"| `HOLD` Recommendations | {ov['hold_recommendations']:,} |",
        f"| Total Recommended Replenishment Units | {ov['total_recommended_reorder_units']:,} |",
        "",
        "### Top 10 Priority Reorder SKUs",
        _df_to_markdown(
            top_stockout[
                [
                    "product_id",
                    "category",
                    "on_hand_qty",
                    "incoming_qty",
                    "expected_daily_demand",
                    "safety_stock",
                    "reorder_point",
                    "stockout_risk",
                    "recommended_order_qty",
                ]
            ]
        ),
        "",
        "### Top 10 Overstocked SKUs",
        _df_to_markdown(
            top_overstock[
                [
                    "product_id",
                    "category",
                    "on_hand_qty",
                    "expected_daily_demand",
                    "reorder_point",
                    "days_of_supply",
                    "annualized_turnover",
                    "overstock_risk",
                    "recommended_action",
                ]
            ]
        ),
        "",
        "---",
        "",
        "## 3. Sample Explainable Recommendation Audit Payload",
        "",
        "```json",
        json.dumps(sample_rec, indent=2),
        "```",
        "",
    ]

    REPORT_OUTPUT_PATH.write_text("\n".join(report_lines), encoding="utf-8")
    print(f"[OK] Saved recommendations : {RECOMMENDATIONS_JSON_PATH}")
    print(f"[OK] Saved report          : {REPORT_OUTPUT_PATH}")


if __name__ == "__main__":
    main()
