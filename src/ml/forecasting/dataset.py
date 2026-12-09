"""Contiguous multi-series demand dataset extraction from PostgreSQL."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from typing import Any

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine

from src.analytics.sales import DEFAULT_ACTIVE_END, DEFAULT_ACTIVE_START


def build_daily_demand_panel(
    engine: Engine,
    start_date: date = DEFAULT_ACTIVE_START,
    end_date: date = DEFAULT_ACTIVE_END,
    top_n_categories: int = 12,
    include_total_marketplace: bool = True,
) -> pd.DataFrame:
    """Build contiguous daily demand panel with known-future calendar covariates."""
    params: dict[str, Any] = {
        "start_ts": datetime.combine(start_date, time.min),
        "end_ts_excl": datetime.combine(end_date + timedelta(days=1), time.min),
        "start_date": start_date,
        "end_date": end_date,
        "top_n": top_n_categories,
    }

    top_cat_query = text(
        """
        SELECT pc.category_name_en AS category
        FROM orders o
        INNER JOIN order_items oi ON o.order_id = oi.order_id
        INNER JOIN products p ON oi.product_id = p.product_id
        INNER JOIN product_categories pc ON p.category_name_pt = pc.category_name_pt
        WHERE o.order_status NOT IN ('canceled', 'unavailable')
          AND o.order_purchase_timestamp >= :start_ts
          AND o.order_purchase_timestamp < :end_ts_excl
          AND pc.category_name_en <> 'unknown'
        GROUP BY pc.category_name_en
        ORDER BY COUNT(*) DESC
        LIMIT :top_n
        """
    )

    with engine.connect() as conn:
        top_categories = [r[0] for r in conn.execute(top_cat_query, params).all()]

    cal_query = text(
        """
        SELECT
            calendar_date AS date,
            year,
            quarter,
            month,
            week_of_year,
            day_of_month,
            day_of_week,
            is_weekend,
            is_holiday,
            holiday_name
        FROM calendar_dates
        WHERE calendar_date >= :start_date
          AND calendar_date <= :end_date
        ORDER BY calendar_date ASC
        """
    )
    calendar_df = pd.read_sql_query(cal_query, engine, params=params)
    calendar_df["date"] = pd.to_datetime(calendar_df["date"])

    cat_sales_query = text(
        """
        SELECT
            o.order_purchase_timestamp::DATE AS date,
            pc.category_name_en AS series_id,
            COUNT(*)::FLOAT AS demand,
            COALESCE(SUM(oi.price), 0)::FLOAT AS net_revenue
        FROM orders o
        INNER JOIN order_items oi ON o.order_id = oi.order_id
        INNER JOIN products p ON oi.product_id = p.product_id
        INNER JOIN product_categories pc ON p.category_name_pt = pc.category_name_pt
        WHERE o.order_status NOT IN ('canceled', 'unavailable')
          AND o.order_purchase_timestamp >= :start_ts
          AND o.order_purchase_timestamp < :end_ts_excl
          AND pc.category_name_en = ANY(:categories)
        GROUP BY 1, 2
        """
    )
    cat_sales = pd.read_sql_query(
        cat_sales_query,
        engine,
        params={**params, "categories": top_categories},
    )
    cat_sales["date"] = pd.to_datetime(cat_sales["date"])
    cat_sales["series_type"] = "category"

    frames: list[pd.DataFrame] = []

    if include_total_marketplace:
        tot_query = text(
            """
            SELECT
                o.order_purchase_timestamp::DATE AS date,
                'ALL_MARKETPLACE'::TEXT AS series_id,
                COUNT(*)::FLOAT AS demand,
                COALESCE(SUM(oi.price), 0)::FLOAT AS net_revenue
            FROM orders o
            INNER JOIN order_items oi ON o.order_id = oi.order_id
            WHERE o.order_status NOT IN ('canceled', 'unavailable')
              AND o.order_purchase_timestamp >= :start_ts
              AND o.order_purchase_timestamp < :end_ts_excl
            GROUP BY 1
            """
        )
        tot_sales = pd.read_sql_query(tot_query, engine, params=params)
        tot_sales["date"] = pd.to_datetime(tot_sales["date"])
        tot_sales["series_type"] = "marketplace"
        frames.append(tot_sales)

    frames.append(cat_sales)
    observed = pd.concat(frames, ignore_index=True)

    series_meta = (
        [("ALL_MARKETPLACE", "marketplace")] if include_total_marketplace else []
    ) + [(cat, "category") for cat in top_categories]

    grid_rows = []
    for sid, stype in series_meta:
        grid = calendar_df.copy()
        grid["series_id"] = sid
        grid["series_type"] = stype
        grid_rows.append(grid)

    full_grid = pd.concat(grid_rows, ignore_index=True)
    panel = full_grid.merge(
        observed[["date", "series_id", "demand", "net_revenue"]],
        on=["date", "series_id"],
        how="left",
    )
    panel["demand"] = panel["demand"].fillna(0.0)
    panel["net_revenue"] = panel["net_revenue"].fillna(0.0).round(2)
    panel = panel.sort_values(["series_id", "date"]).reset_index(drop=True)
    return panel
