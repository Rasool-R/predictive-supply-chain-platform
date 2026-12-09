"""Generate reproducible EDA and business analytics summary report from PostgreSQL."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.analytics.fulfillment_eda import (
    get_customer_frequency_distribution,
    get_delivery_performance_summary,
    get_demand_sparsity_profile,
    get_top_sellers_summary,
)
from src.analytics.sales import (
    DEFAULT_ACTIVE_END,
    DEFAULT_ACTIVE_START,
    get_category_performance,
    get_product_ranking,
    get_regional_sales,
    get_revenue_trends,
    get_sales_overview,
    get_seasonality_profile,
)
from src.db.session import engine

OUTPUT_PATH = Path("docs/09_eda_business_analytics_report.md")


def _df_to_markdown(df: pd.DataFrame) -> str:
    """Render DataFrame as a clean GitHub-flavored Markdown table without extra dependencies."""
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


def build_eda_report() -> str:
    """Query PostgreSQL analytics modules and render the Markdown EDA report."""
    overview = get_sales_overview(engine)
    monthly = get_revenue_trends(engine, granularity="month")
    seasonality = get_seasonality_profile(engine)
    categories = get_category_performance(engine, limit=15)
    products = get_product_ranking(engine, limit=10)
    regions = get_regional_sales(engine).head(10)
    delivery = get_delivery_performance_summary(engine)
    sellers = get_top_sellers_summary(engine, min_orders=50, limit=10)
    cust_freq = get_customer_frequency_distribution(engine)
    sparsity = get_demand_sparsity_profile(engine)

    sections = [
        "# Exploratory Data Analysis & Business Analytics Report",
        "",
        (
            f"SQL-backed descriptive analytics computed directly from PostgreSQL over the "
            f"continuous active window **`{DEFAULT_ACTIVE_START}` to `{DEFAULT_ACTIVE_END}`** "
            "(excluding `canceled` and `unavailable` orders)."
        ),
        "",
        "---",
        "",
        "## 1. Executive Sales Overview",
        "",
        "| KPI | Observed Value |",
        "| :--- | ---: |",
        f"| Net Revenue (BRL) | {overview['net_revenue']:,.2f} |",
        f"| Total Freight (BRL) | {overview['total_freight']:,.2f} |",
        f"| Gross Order Value / GMV (BRL) | {overview['gmv']:,.2f} |",
        f"| Valid Orders | {overview['order_count']:,} |",
        f"| Units Sold | {overview['unit_volume']:,} |",
        f"| Unique Active Customers | {overview['unique_customers']:,} |",
        f"| Active Products (SKUs) | {overview['active_products']:,} |",
        f"| Average Order Value (AOV, BRL) | {overview['aov']:,.2f} |",
        f"| Average Units per Order | {overview['avg_items_per_order']:.2f} |",
        "",
        "---",
        "",
        "## 2. Monthly Revenue & Order Trends",
        "",
        _df_to_markdown(monthly),
        "",
        "---",
        "",
        "## 3. Seasonality Patterns",
        "",
        "### Day-of-Week Profile",
        _df_to_markdown(
            seasonality["day_of_week"][
                ["day_name", "avg_daily_revenue", "avg_daily_orders", "avg_daily_units"]
            ]
        ),
        "",
        "### Holiday vs. Regular Days",
        _df_to_markdown(seasonality["holiday_vs_regular"]),
        "",
        "---",
        "",
        "## 4. Top 15 Categories (Revenue Contribution & Half-Period Growth)",
        "",
        _df_to_markdown(
            categories[
                [
                    "category",
                    "net_revenue",
                    "order_count",
                    "unit_volume",
                    "revenue_share_pct",
                    "cumulative_share_pct",
                    "half_period_growth_pct",
                ]
            ]
        ),
        "",
        "---",
        "",
        "## 5. Top 10 Products by Net Revenue",
        "",
        _df_to_markdown(products),
        "",
        "---",
        "",
        "## 6. Top 10 Brazilian States (Regional Sales & Fulfillment)",
        "",
        _df_to_markdown(
            regions[
                [
                    "state",
                    "net_revenue",
                    "order_count",
                    "aov",
                    "revenue_share_pct",
                    "avg_lead_time_days",
                    "otd_rate_pct",
                ]
            ]
        ),
        "",
        "---",
        "",
        "## 7. Customer Purchase Frequency Distribution",
        "",
        _df_to_markdown(cust_freq),
        "",
        "---",
        "",
        "## 8. Fulfillment & Supplier Delivery Reliability",
        "",
        "| Metric | Observed Value |",
        "| :--- | ---: |",
        f"| Delivered Orders Evaluated | {delivery['delivered_orders']:,} |",
        f"| Mean Delivery Lead Time (Days) | {delivery['avg_lead_time_days']:.2f} |",
        f"| Median Delivery Lead Time (Days) | {delivery['median_lead_time_days']:.2f} |",
        f"| 90th Percentile Lead Time (Days) | {delivery['p90_lead_time_days']:.2f} |",
        f"| Lead Time Std Dev (Days) | {delivery['std_lead_time_days']:.2f} |",
        f"| On-Time Delivery (OTD) Rate (%) | {delivery['otd_rate_pct']:.2f}% |",
        f"| Average Delay When Late (Days) | {delivery['avg_late_delay_days']:.2f} |",
        f"| Flagged Chronology Anomalies | {delivery['chronology_anomalies']:,} |",
        "",
        "### Top 10 Sellers (>= 50 Orders)",
        _df_to_markdown(sellers),
        "",
        "---",
        "",
        "## 9. Demand Sparsity Profile (Forecasting Granularity Evidence)",
        "",
        "| Indicator | Count |",
        "| :--- | ---: |",
        f"| Total Active SKUs | {sparsity['total_active_skus']:,} |",
        f"| SKUs with >= 50 Units Sold | {sparsity['skus_with_at_least_50_units']:,} |",
        f"| SKUs with >= 100 Units Sold | {sparsity['skus_with_at_least_100_units']:,} |",
        f"| Median Active Selling Days per SKU | {sparsity['median_sku_active_days']:.1f} |",
        f"| Total Active Categories | {sparsity['total_active_categories']:,} |",
        f"| Categories with >= 1,000 Units Sold | {sparsity['categories_with_at_least_1000_units']:,} |",
        f"| Categories with >= 300 Active Days | {sparsity['categories_with_at_least_300_active_days']:,} |",
        "",
    ]

    return "\n".join(sections)


def main() -> None:
    report = build_eda_report()
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(report, encoding="utf-8")
    print(f"[OK] EDA report generated: {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
