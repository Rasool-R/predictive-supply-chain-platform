"""End-to-end reproducible ingestion, cleaning, validation, and PostgreSQL load pipeline."""

from __future__ import annotations

import logging
import time
from pathlib import Path

import pandas as pd

from src.config.settings import get_settings
from src.data_engineering.calendar_builder import build_calendar_dimension
from src.data_engineering.loader import fetch_database_row_counts, load_tables_to_postgres
from src.data_engineering.transformers import (
    transform_customers,
    transform_geolocation,
    transform_order_items,
    transform_order_payments,
    transform_order_reviews,
    transform_orders,
    transform_product_categories,
    transform_products,
    transform_sellers,
)
from src.data_engineering.validators import DataValidationError, validate_transformed_tables
from src.db.init_db import init_database
from src.db.session import engine

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


def extract_raw_olist(raw_dir: Path) -> dict[str, pd.DataFrame]:
    """Read raw Olist CSV files from local raw data zone."""
    file_map = {
        "translations": "product_category_name_translation.csv",
        "geolocation": "olist_geolocation_dataset.csv",
        "customers": "olist_customers_dataset.csv",
        "sellers": "olist_sellers_dataset.csv",
        "products": "olist_products_dataset.csv",
        "orders": "olist_orders_dataset.csv",
        "order_items": "olist_order_items_dataset.csv",
        "order_payments": "olist_order_payments_dataset.csv",
        "order_reviews": "olist_order_reviews_dataset.csv",
    }

    raw_tables: dict[str, pd.DataFrame] = {}
    for key, filename in file_map.items():
        path = raw_dir / filename
        if not path.exists():
            raise FileNotFoundError(f"Required raw file not found: {path.resolve()}")
        raw_tables[key] = pd.read_csv(path)
        logger.info("Extracted %-20s (%d rows)", filename, len(raw_tables[key]))
    return raw_tables


def transform_all(raw_tables: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """Apply canonical cleaning and transformation rules to all raw tables."""
    transformed = {
        "product_categories": transform_product_categories(
            raw_tables["translations"], raw_tables["products"]
        ),
        "geolocation_zip_prefixes": transform_geolocation(raw_tables["geolocation"]),
        "customers": transform_customers(raw_tables["customers"]),
        "sellers": transform_sellers(raw_tables["sellers"]),
        "products": transform_products(raw_tables["products"]),
        "orders": transform_orders(raw_tables["orders"]),
        "order_items": transform_order_items(raw_tables["order_items"]),
        "order_payments": transform_order_payments(raw_tables["order_payments"]),
        "order_reviews": transform_order_reviews(raw_tables["order_reviews"]),
        "calendar_dates": build_calendar_dimension(),
    }
    return transformed


def run_pipeline(raw_dir: Path | None = None) -> dict[str, int]:
    """Execute full ETL pipeline with pre-load validation and post-load reconciliation."""
    start = time.perf_counter()
    settings = get_settings()
    source_dir = raw_dir or settings.raw_data_dir

    logger.info("Ensuring database schema exists...")
    init_database()

    logger.info("Extracting raw datasets from %s...", source_dir)
    raw_tables = extract_raw_olist(source_dir)

    logger.info("Transforming raw tables into canonical schema...")
    transformed = transform_all(raw_tables)

    logger.info("Running automated pre-load data quality validation...")
    validation = validate_transformed_tables(transformed)
    if not validation.is_valid:
        for err in validation.errors:
            logger.error("Validation error: %s", err)
        raise DataValidationError(
            f"Data validation failed with {len(validation.errors)} error(s)."
        )
    logger.info("Validation passed (%d checks).", len(validation.checks_passed))

    logger.info("Loading validated tables into PostgreSQL via COPY...")
    expected_counts = load_tables_to_postgres(engine, transformed, truncate_first=True)

    db_counts = fetch_database_row_counts(engine)
    for table_name, expected in expected_counts.items():
        actual = db_counts[table_name]
        if actual != expected:
            raise RuntimeError(
                f"Row count mismatch for '{table_name}': expected {expected}, found {actual}."
            )

    elapsed = time.perf_counter() - start
    logger.info("ETL pipeline completed cleanly in %.2f seconds.", elapsed)
    return db_counts


if __name__ == "__main__":
    counts = run_pipeline()
    print("\n[OK] PostgreSQL Load Summary:")
    for tbl, cnt in counts.items():
        print(f"  - {tbl:<26}: {cnt:>10,} rows")
