"""Automated pre-load data quality validation suite."""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd


class DataValidationError(ValueError):
    """Raised when transformed data violates canonical schema or integrity rules."""


@dataclass
class ValidationResult:
    """Structured result of pre-load data quality verification."""

    checks_passed: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    @property
    def is_valid(self) -> bool:
        return len(self.errors) == 0


def _check_pk(
    result: ValidationResult,
    table_name: str,
    df: pd.DataFrame,
    pk_cols: list[str],
) -> None:
    if df.empty:
        result.errors.append(f"{table_name}: table is empty.")
        return

    for col in pk_cols:
        nulls = int(df[col].isna().sum())
        if nulls > 0:
            result.errors.append(f"{table_name}: PK column '{col}' contains {nulls} nulls.")

    dups = int(df.duplicated(subset=pk_cols).sum())
    if dups > 0:
        result.errors.append(f"{table_name}: PK {pk_cols} contains {dups} duplicate keys.")
    else:
        result.checks_passed.append(f"{table_name}: PK {pk_cols} unique ({len(df):,} rows)")


def _check_fk(
    result: ValidationResult,
    child_name: str,
    child_df: pd.DataFrame,
    child_col: str,
    parent_name: str,
    parent_df: pd.DataFrame,
    parent_col: str,
) -> None:
    missing_mask = ~child_df[child_col].isin(parent_df[parent_col])
    orphan_count = int(missing_mask.sum())
    if orphan_count > 0:
        result.errors.append(
            f"FK violation: {child_name}.{child_col} -> {parent_name}.{parent_col} "
            f"has {orphan_count} orphan rows."
        )
    else:
        result.checks_passed.append(f"FK valid: {child_name}.{child_col} -> {parent_name}.{parent_col}")


def validate_transformed_tables(tables: dict[str, pd.DataFrame]) -> ValidationResult:
    """Validate primary keys, foreign keys, and domain constraints across all tables."""
    res = ValidationResult()

    pk_rules: dict[str, list[str]] = {
        "product_categories": ["category_name_pt"],
        "geolocation_zip_prefixes": ["zip_code_prefix"],
        "customers": ["customer_id"],
        "sellers": ["seller_id"],
        "products": ["product_id"],
        "orders": ["order_id"],
        "order_items": ["order_id", "order_item_id"],
        "order_payments": ["order_id", "payment_sequential"],
        "order_reviews": ["review_id", "order_id"],
        "calendar_dates": ["calendar_date"],
    }

    for table_name, pk_cols in pk_rules.items():
        if table_name not in tables:
            res.errors.append(f"Missing required table '{table_name}' in payload.")
            continue
        _check_pk(res, table_name, tables[table_name], pk_cols)

    if not res.is_valid:
        return res

    # Referential integrity checks
    _check_fk(
        res,
        "products",
        tables["products"],
        "category_name_pt",
        "product_categories",
        tables["product_categories"],
        "category_name_pt",
    )
    _check_fk(
        res,
        "orders",
        tables["orders"],
        "customer_id",
        "customers",
        tables["customers"],
        "customer_id",
    )
    _check_fk(
        res,
        "order_items",
        tables["order_items"],
        "order_id",
        "orders",
        tables["orders"],
        "order_id",
    )
    _check_fk(
        res,
        "order_items",
        tables["order_items"],
        "product_id",
        "products",
        tables["products"],
        "product_id",
    )
    _check_fk(
        res,
        "order_items",
        tables["order_items"],
        "seller_id",
        "sellers",
        tables["sellers"],
        "seller_id",
    )
    _check_fk(
        res,
        "order_payments",
        tables["order_payments"],
        "order_id",
        "orders",
        tables["orders"],
        "order_id",
    )
    _check_fk(
        res,
        "order_reviews",
        tables["order_reviews"],
        "order_id",
        "orders",
        tables["orders"],
        "order_id",
    )

    # Domain sanity checks
    items = tables["order_items"]
    if int((items["price"] <= 0).sum()) > 0:
        res.errors.append("order_items: found rows with price <= 0.")
    else:
        res.checks_passed.append("order_items: all price > 0")

    if int((items["freight_value"] < 0).sum()) > 0:
        res.errors.append("order_items: found rows with freight_value < 0.")
    else:
        res.checks_passed.append("order_items: all freight_value >= 0")

    payments = tables["order_payments"]
    if int((payments["payment_value"] < 0).sum()) > 0:
        res.errors.append("order_payments: found rows with payment_value < 0.")
    else:
        res.checks_passed.append("order_payments: all payment_value >= 0")

    reviews = tables["order_reviews"]
    invalid_scores = int((~reviews["review_score"].between(1, 5)).sum())
    if invalid_scores > 0:
        res.errors.append(f"order_reviews: found {invalid_scores} review scores outside 1..5.")
    else:
        res.checks_passed.append("order_reviews: all review_score in [1, 5]")

    orders = tables["orders"]
    order_dates = set(orders["order_purchase_timestamp"].dt.date.unique())
    calendar_dates = set(tables["calendar_dates"]["calendar_date"].unique())
    uncovered_dates = order_dates - calendar_dates
    if uncovered_dates:
        res.errors.append(f"calendar_dates: missing {len(uncovered_dates)} dates present in orders.")
    else:
        res.checks_passed.append("calendar_dates: full coverage of all order purchase dates")

    return res
