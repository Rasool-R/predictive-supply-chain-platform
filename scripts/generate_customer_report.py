"""Generate Customer Behavior, RFM Segmentation, Clustering, and Cohort Retention report."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.analytics.customers import (
    compute_cohort_retention,
    compute_customer_rfm,
    evaluate_clv_feasibility,
    identify_declining_customers,
    run_customer_clustering,
    summarize_rfm_segments,
)
from src.analytics.sales import DEFAULT_ACTIVE_END, DEFAULT_ACTIVE_START
from src.db.session import engine

OUTPUT_PATH = Path("docs/10_customer_analytics_report.md")


def _df_to_markdown(df: pd.DataFrame) -> str:
    """Render DataFrame as a clean GitHub-flavored Markdown table."""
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


def build_customer_report() -> str:
    """Execute customer analytics pipelines and format Markdown report."""
    rfm = compute_customer_rfm(engine)
    rfm_summary = summarize_rfm_segments(rfm)
    clv_check = evaluate_clv_feasibility(rfm)
    clustering = run_customer_clustering(rfm, k_candidates=(3, 4, 5))
    cohorts = compute_cohort_retention(engine, max_periods=8)
    declining = identify_declining_customers(rfm, inactive_threshold_days=180, limit=10)

    cohort_matrix = cohorts["matrix"].reset_index()

    sections = [
        "# Customer Behavior, Segmentation & Cohort Retention Report",
        "",
        (
            f"Observed customer analytics computed from PostgreSQL over "
            f"**`{DEFAULT_ACTIVE_START}` to `{DEFAULT_ACTIVE_END}`** using persistent "
            "`customer_unique_id` identities."
        ),
        "",
        "---",
        "",
        "## 1. CLV Feasibility & Data Guardrail Assessment",
        "",
        f"- **Unique Active Customers:** {clv_check['total_unique_customers']:,}",
        f"- **Repeat Customers (>= 2 Orders):** {clv_check['repeat_customers']:,}",
        f"- **Observed Repeat Purchase Rate:** {clv_check['repeat_rate_pct']:.2f}%",
        f"- **Mean Purchase Frequency:** {clv_check['avg_frequency']:.3f} orders/customer",
        f"- **Predictive CLV Supported:** `{clv_check['is_predictive_clv_supported']}`",
        "",
        f"> **Assessment:** {clv_check['rationale']}",
        "",
        "---",
        "",
        "## 2. Observed RFM Segmentation Summary",
        "",
        _df_to_markdown(rfm_summary),
        "",
        "---",
        "",
        "## 3. Unsupervised Clustering Evaluation & Segment Profiles",
        "",
        "### Algorithm & Cluster Count Comparison (Log-Transformed Standardized RFM Features)",
        _df_to_markdown(clustering["benchmarks"]),
        "",
        f"### Selected K-Means Cluster Profiles (`k = {clustering['selected_k']}`)",
        _df_to_markdown(
            clustering["cluster_profiles"][
                [
                    "cluster_id",
                    "cluster_label",
                    "customer_count",
                    "customer_share_pct",
                    "total_revenue",
                    "revenue_share_pct",
                    "avg_recency_days",
                    "avg_frequency",
                    "avg_monetary",
                    "avg_categories",
                ]
            ]
        ),
        "",
        "---",
        "",
        "## 4. Monthly Acquisition Cohort Retention Matrix (%)",
        "",
        _df_to_markdown(cohort_matrix),
        "",
        "---",
        "",
        "## 5. Top 10 At-Risk Repeat Customers (Recency >= 180 Days)",
        "",
        _df_to_markdown(declining),
        "",
    ]
    return "\n".join(sections)


def main() -> None:
    report = build_customer_report()
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(report, encoding="utf-8")
    print(f"[OK] Customer analytics report generated: {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
