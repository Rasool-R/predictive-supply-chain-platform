"""Automated data quality profiler for the Olist Brazilian E-Commerce dataset.

Inspects raw CSV files located in `data/raw/olist/` and generates a verified
Markdown report at `docs/08_data_quality_report.md`.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import pandas as pd

RAW_DATA_DIR = Path("data/raw/olist")
REPORT_OUTPUT_PATH = Path("docs/08_data_quality_report.md")

EXPECTED_FILES: dict[str, dict[str, Any]] = {
    "olist_customers_dataset.csv": {
        "pk": ["customer_id"],
        "date_cols": [],
    },
    "olist_orders_dataset.csv": {
        "pk": ["order_id"],
        "date_cols": [
            "order_purchase_timestamp",
            "order_approved_at",
            "order_delivered_carrier_date",
            "order_delivered_customer_date",
            "order_estimated_delivery_date",
        ],
    },
    "olist_order_items_dataset.csv": {
        "pk": ["order_id", "order_item_id"],
        "date_cols": ["shipping_limit_date"],
    },
    "olist_order_payments_dataset.csv": {
        "pk": ["order_id", "payment_sequential"],
        "date_cols": [],
    },
    "olist_order_reviews_dataset.csv": {
        "pk": ["review_id"],
        "date_cols": ["review_creation_date", "review_answer_timestamp"],
    },
    "olist_products_dataset.csv": {
        "pk": ["product_id"],
        "date_cols": [],
    },
    "olist_sellers_dataset.csv": {
        "pk": ["seller_id"],
        "date_cols": [],
    },
    "olist_geolocation_dataset.csv": {
        "pk": [],
        "date_cols": [],
    },
    "product_category_name_translation.csv": {
        "pk": ["product_category_name"],
        "date_cols": [],
    },
}


def load_raw_tables(data_dir: Path) -> dict[str, pd.DataFrame]:
    """Load all expected raw CSV files and fail fast if any are missing."""
    missing = [fname for fname in EXPECTED_FILES if not (data_dir / fname).exists()]
    if missing:
        print(f"[ERROR] Missing dataset files in '{data_dir.resolve()}':")
        for fname in missing:
            print(f"  - {fname}")
        print(
            "\nDownload the Olist Brazilian E-Commerce dataset from Kaggle "
            "(olistbr/brazilian-ecommerce) and extract all 9 CSV files into:\n"
            f"  {data_dir.resolve()}"
        )
        sys.exit(1)

    tables: dict[str, pd.DataFrame] = {}
    for fname in EXPECTED_FILES:
        tables[fname] = pd.read_csv(data_dir / fname)
    return tables


def profile_table(name: str, df: pd.DataFrame, meta: dict[str, Any]) -> dict[str, Any]:
    """Compute structural, null, duplicate, primary-key, and temporal metrics."""
    row_count = len(df)
    col_count = df.shape[1]
    exact_dups = int(df.duplicated().sum())

    pk_cols = meta["pk"]
    pk_dups = int(df.duplicated(subset=pk_cols).sum()) if pk_cols else None

    null_summary = []
    for col in df.columns:
        null_cnt = int(df[col].isna().sum())
        null_pct = (null_cnt / row_count * 100.0) if row_count > 0 else 0.0
        if null_cnt > 0:
            null_summary.append((col, null_cnt, null_pct))

    date_bounds = []
    for col in meta["date_cols"]:
        parsed = pd.to_datetime(df[col], errors="coerce")
        invalid_cnt = int(parsed.isna().sum() - df[col].isna().sum())
        date_bounds.append(
            {
                "column": col,
                "min": str(parsed.min()) if parsed.notna().any() else "N/A",
                "max": str(parsed.max()) if parsed.notna().any() else "N/A",
                "invalid_parse": invalid_cnt,
            }
        )

    return {
        "name": name,
        "rows": row_count,
        "cols": col_count,
        "exact_dups": exact_dups,
        "pk_cols": pk_cols,
        "pk_dups": pk_dups,
        "nulls": null_summary,
        "date_bounds": date_bounds,
    }


def run_domain_checks(tables: dict[str, pd.DataFrame]) -> dict[str, Any]:
    """Run cross-table referential integrity and business domain sanity checks."""
    orders = tables["olist_orders_dataset.csv"].copy()
    items = tables["olist_order_items_dataset.csv"].copy()
    customers = tables["olist_customers_dataset.csv"].copy()
    products = tables["olist_products_dataset.csv"].copy()
    sellers = tables["olist_sellers_dataset.csv"].copy()
    payments = tables["olist_order_payments_dataset.csv"].copy()
    translations = tables["product_category_name_translation.csv"].copy()

    # Order status distribution
    status_counts = orders["order_status"].value_counts(dropna=False).to_dict()

    # Repeat customer check via customer_unique_id
    orders_with_cust = orders.merge(
        customers[["customer_id", "customer_unique_id"]], on="customer_id", how="left"
    )
    orders_per_unique_cust = orders_with_cust.groupby("customer_unique_id")["order_id"].nunique()
    total_unique_customers = int(orders_per_unique_cust.shape[0])
    repeat_customers = int((orders_per_unique_cust >= 2).sum())
    repeat_rate_pct = (
        (repeat_customers / total_unique_customers * 100.0) if total_unique_customers > 0 else 0.0
    )

    # Referential integrity checks
    orphan_checks = {
        "orders.customer_id -> customers.customer_id": int(
            (~orders["customer_id"].isin(customers["customer_id"])).sum()
        ),
        "order_items.order_id -> orders.order_id": int(
            (~items["order_id"].isin(orders["order_id"])).sum()
        ),
        "order_items.product_id -> products.product_id": int(
            (~items["product_id"].isin(products["product_id"])).sum()
        ),
        "order_items.seller_id -> sellers.seller_id": int(
            (~items["seller_id"].isin(sellers["seller_id"])).sum()
        ),
        "payments.order_id -> orders.order_id": int(
            (~payments["order_id"].isin(orders["order_id"])).sum()
        ),
    }

    # Orders without items or payments
    orders_without_items = int((~orders["order_id"].isin(items["order_id"])).sum())
    orders_without_payments = int((~orders["order_id"].isin(payments["order_id"])).sum())

    # Untranslated product categories
    non_null_cats = set(products["product_category_name"].dropna().unique())
    translated_cats = set(translations["product_category_name"].dropna().unique())
    untranslated_cats = sorted(non_null_cats - translated_cats)

    # Numeric sanity checks
    non_positive_price = int((items["price"] <= 0).sum())
    negative_freight = int((items["freight_value"] < 0).sum())
    non_positive_payment = int((payments["payment_value"] <= 0).sum())

    # Chronological sanity checks
    purchase_ts = pd.to_datetime(orders["order_purchase_timestamp"], errors="coerce")
    approved_ts = pd.to_datetime(orders["order_approved_at"], errors="coerce")
    carrier_ts = pd.to_datetime(orders["order_delivered_carrier_date"], errors="coerce")
    delivered_ts = pd.to_datetime(orders["order_delivered_customer_date"], errors="coerce")
    estimated_ts = pd.to_datetime(orders["order_estimated_delivery_date"], errors="coerce")

    chronology_anomalies = {
        "approved_before_purchase": int((approved_ts < purchase_ts).sum()),
        "carrier_before_purchase": int((carrier_ts < purchase_ts).sum()),
        "delivered_before_purchase": int((delivered_ts < purchase_ts).sum()),
        "delivered_before_carrier": int((delivered_ts < carrier_ts).sum()),
    }

    # Delivery performance baseline (delivered orders only)
    delivered_mask = (
        (orders["order_status"] == "delivered")
        & delivered_ts.notna()
        & estimated_ts.notna()
        & purchase_ts.notna()
    )
    lead_days = (delivered_ts[delivered_mask] - purchase_ts[delivered_mask]).dt.total_seconds() / 86400.0
    delay_days = (delivered_ts[delivered_mask] - estimated_ts[delivered_mask]).dt.total_seconds() / 86400.0
    on_time_rate_pct = float((delay_days <= 0).mean() * 100.0) if len(delay_days) > 0 else 0.0

    # Monthly order volume check (for boundary truncation visibility)
    monthly_orders = (
        purchase_ts.dt.to_period("M").value_counts().sort_index()
    )

    return {
        "status_counts": status_counts,
        "total_unique_customers": total_unique_customers,
        "repeat_customers": repeat_customers,
        "repeat_rate_pct": repeat_rate_pct,
        "orphan_checks": orphan_checks,
        "orders_without_items": orders_without_items,
        "orders_without_payments": orders_without_payments,
        "untranslated_cats": untranslated_cats,
        "non_positive_price": non_positive_price,
        "negative_freight": negative_freight,
        "non_positive_payment": non_positive_payment,
        "chronology_anomalies": chronology_anomalies,
        "delivery_stats": {
            "delivered_count": int(delivered_mask.sum()),
            "avg_lead_days": float(lead_days.mean()),
            "median_lead_days": float(lead_days.median()),
            "std_lead_days": float(lead_days.std()),
            "on_time_rate_pct": on_time_rate_pct,
        },
        "monthly_orders": {str(k): int(v) for k, v in monthly_orders.items()},
    }


def render_markdown_report(
    profiles: list[dict[str, Any]], domain: dict[str, Any]
) -> str:
    """Format profiling results into a clean Markdown Data Quality Report."""
    lines: list[str] = [
        "# Raw Data Quality Report",
        "",
        "Automated profiling audit of the Olist Brazilian E-Commerce raw CSV files (`data/raw/olist/`).",
        "",
        "---",
        "",
        "## 1. Table Inventory & Key Uniqueness",
        "",
        "| File | Rows | Columns | Exact Duplicate Rows | Candidate PK | PK Duplicates |",
        "| :--- | ---: | ---: | ---: | :--- | ---: |",
    ]

    for p in profiles:
        pk_str = ", ".join(p["pk_cols"]) if p["pk_cols"] else "*(none)*"
        pk_dups = str(p["pk_dups"]) if p["pk_dups"] is not None else "N/A"
        lines.append(
            f"| `{p['name']}` | {p['rows']:,} | {p['cols']} | {p['exact_dups']:,} | `{pk_str}` | {pk_dups} |"
        )

    lines.extend(["", "---", "", "## 2. Missing Value Profile", ""])
    lines.append("| File | Column | Null Count | Null Rate (%) |")
    lines.append("| :--- | :--- | ---: | ---: |")
    any_nulls = False
    for p in profiles:
        for col, cnt, pct in p["nulls"]:
            any_nulls = True
            lines.append(f"| `{p['name']}` | `{col}` | {cnt:,} | {pct:.2f}% |")
    if not any_nulls:
        lines.append("| *(none)* | *(no missing values detected)* | 0 | 0.00% |")

    lines.extend(["", "---", "", "## 3. Temporal Coverage", ""])
    lines.append("| File | Timestamp Column | Min Timestamp | Max Timestamp | Parse Errors |")
    lines.append("| :--- | :--- | :--- | :--- | ---: |")
    for p in profiles:
        for b in p["date_bounds"]:
            lines.append(
                f"| `{p['name']}` | `{b['column']}` | `{b['min']}` | `{b['max']}` | {b['invalid_parse']} |"
            )

    lines.extend(["", "---", "", "## 4. Referential Integrity & Orphan Checks", ""])
    lines.append("| Relationship | Orphan Record Count |")
    lines.append("| :--- | ---: |")
    for rel, cnt in domain["orphan_checks"].items():
        lines.append(f"| `{rel}` | {cnt:,} |")
    lines.append(f"| `orders` with zero matching `order_items` | {domain['orders_without_items']:,} |")
    lines.append(f"| `orders` with zero matching `payments` | {domain['orders_without_payments']:,} |")

    lines.extend(["", "---", "", "## 5. Domain Sanity & Chronological Checks", ""])
    lines.append("### Order Status Distribution")
    lines.append("| Order Status | Order Count |")
    lines.append("| :--- | ---: |")
    for status, cnt in domain["status_counts"].items():
        lines.append(f"| `{status}` | {cnt:,} |")

    lines.extend(
        [
            "",
            "### Numeric & Category Checks",
            f"- Line items with `price <= 0`: **{domain['non_positive_price']:,}**",
            f"- Line items with `freight_value < 0`: **{domain['negative_freight']:,}**",
            f"- Payment records with `payment_value <= 0`: **{domain['non_positive_payment']:,}**",
            f"- Untranslated non-null product categories ({len(domain['untranslated_cats'])}): "
            + (
                ", ".join(f"`{c}`" for c in domain["untranslated_cats"])
                if domain["untranslated_cats"]
                else "None"
            ),
            "",
            "### Chronological Consistency Anomalies",
            "| Anomaly Rule | Affected Orders |",
            "| :--- | ---: |",
        ]
    )
    for rule, cnt in domain["chronology_anomalies"].items():
        lines.append(f"| `{rule}` | {cnt:,} |")

    ds = domain["delivery_stats"]
    lines.extend(
        [
            "",
            "---",
            "",
            "## 6. Key Analytical Baseline Signals",
            "",
            "### Customer Repeat-Purchase Feasibility (CLV Guardrail)",
            f"- Total distinct `customer_unique_id`: **{domain['total_unique_customers']:,}**",
            f"- Repeat customers ($\ge 2$ orders): **{domain['repeat_customers']:,}**",
            f"- Observed Repeat Purchase Rate: **{domain['repeat_rate_pct']:.2f}%**",
            "",
            "### Fulfillment & Delivery Lead Time Baseline (Delivered Orders)",
            f"- Evaluated delivered orders: **{ds['delivered_count']:,}**",
            f"- Mean order-to-delivery lead time: **{ds['avg_lead_days']:.2f} days** (median: **{ds['median_lead_days']:.2f}**, std: **{ds['std_lead_days']:.2f}**)",
            f"- Observed On-Time Delivery (OTD) rate (`delivered <= estimated`): **{ds['on_time_rate_pct']:.2f}%**",
            "",
            "### Monthly Order Volume (Boundary Truncation Audit)",
            "| Year-Month | Orders |",
            "| :--- | ---: |",
        ]
    )
    for ym, cnt in domain["monthly_orders"].items():
        lines.append(f"| `{ym}` | {cnt:,} |")

    lines.append("")
    return "\n".join(lines)


def main() -> None:
    tables = load_raw_tables(RAW_DATA_DIR)
    profiles = [
        profile_table(fname, tables[fname], meta)
        for fname, meta in EXPECTED_FILES.items()
    ]
    domain = run_domain_checks(tables)
    report_md = render_markdown_report(profiles, domain)

    REPORT_OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_OUTPUT_PATH.write_text(report_md, encoding="utf-8")

    print(f"[OK] Data quality report generated: {REPORT_OUTPUT_PATH}")
    print(f"     Unique customers : {domain['total_unique_customers']:,}")
    print(f"     Repeat rate      : {domain['repeat_rate_pct']:.2f}%")
    print(f"     Delivered orders : {domain['delivery_stats']['delivered_count']:,}")
    print(f"     OTD rate         : {domain['delivery_stats']['on_time_rate_pct']:.2f}%")
    print(f"     Untranslated cats: {domain['untranslated_cats']}")


if __name__ == "__main__":
    main()