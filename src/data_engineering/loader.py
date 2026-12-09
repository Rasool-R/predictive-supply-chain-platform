"""Idempotent PostgreSQL bulk loader using psycopg3 native COPY."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import numpy as np
import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine

LOAD_ORDER: list[str] = [
    "product_categories",
    "geolocation_zip_prefixes",
    "customers",
    "sellers",
    "products",
    "calendar_dates",
    "orders",
    "order_items",
    "order_payments",
    "order_reviews",
]


def _normalize_cell(value: Any) -> Any:
    """Convert pandas/NumPy scalars and missing values to psycopg3-compatible Python types."""
    if value is None or pd.isna(value):
        return None
    if isinstance(value, pd.Timestamp):
        return value.to_pydatetime()
    if isinstance(value, np.bool_):
        return bool(value)
    if isinstance(value, np.integer):
        return int(value)
    if isinstance(value, np.floating):
        return float(value)
    if isinstance(value, str):
        return value.replace("\x00", "")
    return value


def _iter_python_rows(df: pd.DataFrame) -> Iterator[tuple[Any, ...]]:
    """Yield tuples of native Python objects for fast psycopg3 COPY insertion."""
    for row in df.itertuples(index=False, name=None):
        yield tuple(_normalize_cell(val) for val in row)


def load_tables_to_postgres(
    engine: Engine,
    tables: dict[str, pd.DataFrame],
    truncate_first: bool = True,
) -> dict[str, int]:
    """Atomically load canonical DataFrames into PostgreSQL in foreign-key dependency order."""
    loaded_counts: dict[str, int] = {}
    raw_conn = engine.raw_connection()

    try:
        with raw_conn.cursor() as cur:
            if truncate_first:
                reverse_tables = ", ".join(reversed(LOAD_ORDER))
                cur.execute(f"TRUNCATE TABLE {reverse_tables} CASCADE")

            for table_name in LOAD_ORDER:
                df = tables[table_name]
                cols_sql = ", ".join(df.columns)
                copy_sql = f"COPY {table_name} ({cols_sql}) FROM STDIN"

                with cur.copy(copy_sql) as copy:
                    for row in _iter_python_rows(df):
                        copy.write_row(row)

                loaded_counts[table_name] = len(df)

        raw_conn.commit()
    except Exception:
        raw_conn.rollback()
        raise
    finally:
        raw_conn.close()

    return loaded_counts


def fetch_database_row_counts(engine: Engine) -> dict[str, int]:
    """Query exact row counts from PostgreSQL for post-load reconciliation."""
    counts: dict[str, int] = {}
    with engine.connect() as conn:
        for table_name in LOAD_ORDER:
            counts[table_name] = int(
                conn.execute(text(f"SELECT COUNT(*) FROM {table_name}")).scalar_one()
            )
    return counts
