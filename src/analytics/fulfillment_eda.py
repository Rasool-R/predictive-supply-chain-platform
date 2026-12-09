"""Exploratory analytics for fulfillment, seller delivery reliability, and customer repeat depth."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from typing import Any

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine

from src.analytics.sales import DEFAULT_ACTIVE_END, DEFAULT_ACTIVE_START


def _date_params(start_date: date | None, end_date: date | None) -> tuple[str, dict[str, Any]]:
    clauses: list[str] = []
    params: dict[str, Any] = {}
    if start_date is not None:
        clauses.append("o.order_purchase_timestamp >= :start_ts")
        params["start_ts"] = datetime.combine(start_date, time.min)
    if end_date is not None:
        clauses.append("o.order_purchase_timestamp < :end_ts_excl")
        params["end_ts_excl"] = datetime.combine(end_date + timedelta(days=1), time.min)
    return (" AND ".join(clauses), params)


def get_delivery_performance_summary(
    engine: Engine,
    start_date: date | None = DEFAULT_ACTIVE_START,
    end_date: date | None = DEFAULT_ACTIVE_END,
) -> dict[str, Any]:
    """Summarize order-to-delivery lead time distribution and on-time delivery rate."""
    date_sql, params = _date_params(start_date, end_date)
    where_extra = f"AND {date_sql}" if date_sql else ""

    query = text(
        f"""
        SELECT
            COUNT(*)::INT AS delivered_orders,
            AVG(o.delivery_lead_time_days)::FLOAT AS avg_lead_time_days,
            PERCENTILE_CONT(0.5) WITHIN GROUP (
                ORDER BY o.delivery_lead_time_days
            )::FLOAT AS median_lead_time_days,
            PERCENTILE_CONT(0.9) WITHIN GROUP (
                ORDER BY o.delivery_lead_time_days
            )::FLOAT AS p90_lead_time_days,
            STDDEV_SAMP(o.delivery_lead_time_days)::FLOAT AS std_lead_time_days,
            AVG(
                CASE WHEN o.delivery_delay_days <= 0 THEN 100.0 ELSE 0.0 END
            )::FLOAT AS otd_rate_pct,
            AVG(
                CASE WHEN o.delivery_delay_days > 0 THEN o.delivery_delay_days END
            )::FLOAT AS avg_late_delay_days,
            SUM(CASE WHEN o.has_chronology_anomaly THEN 1 ELSE 0 END)::INT AS chronology_anomalies
        FROM orders o
        WHERE o.order_status = 'delivered'
          AND o.delivery_lead_time_days IS NOT NULL
          AND o.delivery_delay_days IS NOT NULL
        {where_extra}
        """
    )

    with engine.connect() as conn:
        row = conn.execute(query, params).mappings().one()

    return {
        "delivered_orders": int(row["delivered_orders"]),
        "avg_lead_time_days": round(float(row["avg_lead_time_days"] or 0.0), 2),
        "median_lead_time_days": round(float(row["median_lead_time_days"] or 0.0), 2),
        "p90_lead_time_days": round(float(row["p90_lead_time_days"] or 0.0), 2),
        "std_lead_time_days": round(float(row["std_lead_time_days"] or 0.0), 2),
        "otd_rate_pct": round(float(row["otd_rate_pct"] or 0.0), 2),
        "avg_late_delay_days": round(float(row["avg_late_delay_days"] or 0.0), 2),
        "chronology_anomalies": int(row["chronology_anomalies"] or 0),
    }


def get_top_sellers_summary(
    engine: Engine,
    start_date: date | None = DEFAULT_ACTIVE_START,
    end_date: date | None = DEFAULT_ACTIVE_END,
    min_orders: int = 50,
    limit: int = 15,
) -> pd.DataFrame:
    """Evaluate active sellers by revenue, fulfilled volume, lead time, and OTD rate."""
    date_sql, params = _date_params(start_date, end_date)
    where_extra = f"AND {date_sql}" if date_sql else ""
    params["min_orders"] = min_orders
    params["limit"] = limit

    query = text(
        f"""
        SELECT
            oi.seller_id,
            s.state AS seller_state,
            COALESCE(SUM(oi.price), 0)::FLOAT AS net_revenue,
            COUNT(DISTINCT o.order_id)::INT AS order_count,
            COUNT(*)::INT AS unit_volume,
            AVG(
                CASE WHEN o.order_status = 'delivered' THEN o.delivery_lead_time_days END
            )::FLOAT AS avg_lead_time_days,
            STDDEV_SAMP(
                CASE WHEN o.order_status = 'delivered' THEN o.delivery_lead_time_days END
            )::FLOAT AS std_lead_time_days,
            AVG(
                CASE
                    WHEN o.order_status = 'delivered' AND o.delivery_delay_days IS NOT NULL
                    THEN CASE WHEN o.delivery_delay_days <= 0 THEN 100.0 ELSE 0.0 END
                END
            )::FLOAT AS otd_rate_pct
        FROM orders o
        INNER JOIN order_items oi ON o.order_id = oi.order_id
        INNER JOIN sellers s ON oi.seller_id = s.seller_id
        WHERE o.order_status NOT IN ('canceled', 'unavailable')
        {where_extra}
        GROUP BY oi.seller_id, s.state
        HAVING COUNT(DISTINCT o.order_id) >= :min_orders
        ORDER BY net_revenue DESC
        LIMIT :limit
        """
    )

    df = pd.read_sql_query(query, engine, params=params)
    if df.empty:
        return df

    for col in ("net_revenue", "avg_lead_time_days", "std_lead_time_days", "otd_rate_pct"):
        df[col] = df[col].round(2)
    return df


def get_customer_frequency_distribution(
    engine: Engine,
    start_date: date | None = DEFAULT_ACTIVE_START,
    end_date: date | None = DEFAULT_ACTIVE_END,
) -> pd.DataFrame:
    """Compute distribution of valid orders per persistent customer_unique_id."""
    date_sql, params = _date_params(start_date, end_date)
    where_extra = f"AND {date_sql}" if date_sql else ""

    query = text(
        f"""
        WITH cust_orders AS (
            SELECT
                c.customer_unique_id,
                COUNT(DISTINCT o.order_id)::INT AS order_count,
                COALESCE(SUM(oi.price), 0)::FLOAT AS total_spend
            FROM orders o
            INNER JOIN customers c ON o.customer_id = c.customer_id
            INNER JOIN order_items oi ON o.order_id = oi.order_id
            WHERE o.order_status NOT IN ('canceled', 'unavailable')
            {where_extra}
            GROUP BY c.customer_unique_id
        )
        SELECT
            CASE
                WHEN order_count = 1 THEN '1 order'
                WHEN order_count = 2 THEN '2 orders'
                WHEN order_count = 3 THEN '3 orders'
                ELSE '4+ orders'
            END AS frequency_bucket,
            COUNT(*)::INT AS customer_count,
            ROUND(AVG(total_spend)::NUMERIC, 2)::FLOAT AS avg_spend
        FROM cust_orders
        GROUP BY 1
        ORDER BY 1 ASC
        """
    )

    df = pd.read_sql_query(query, engine, params=params)
    if df.empty:
        return df

    total_customers = int(df["customer_count"].sum())
    df["customer_share_pct"] = (df["customer_count"] / total_customers * 100.0).round(2)
    return df


def get_demand_sparsity_profile(
    engine: Engine,
    start_date: date | None = DEFAULT_ACTIVE_START,
    end_date: date | None = DEFAULT_ACTIVE_END,
) -> dict[str, Any]:
    """Evaluate SKU vs. category demand density to guide forecasting granularity."""
    date_sql, params = _date_params(start_date, end_date)
    where_extra = f"AND {date_sql}" if date_sql else ""

    sku_query = text(
        f"""
        SELECT
            oi.product_id,
            COUNT(*)::INT AS total_units,
            COUNT(DISTINCT o.order_purchase_timestamp::DATE)::INT AS active_days
        FROM orders o
        INNER JOIN order_items oi ON o.order_id = oi.order_id
        WHERE o.order_status NOT IN ('canceled', 'unavailable')
        {where_extra}
        GROUP BY oi.product_id
        """
    )
    cat_query = text(
        f"""
        SELECT
            pc.category_name_en AS category,
            COUNT(*)::INT AS total_units,
            COUNT(DISTINCT o.order_purchase_timestamp::DATE)::INT AS active_days
        FROM orders o
        INNER JOIN order_items oi ON o.order_id = oi.order_id
        INNER JOIN products p ON oi.product_id = p.product_id
        INNER JOIN product_categories pc ON p.category_name_pt = pc.category_name_pt
        WHERE o.order_status NOT IN ('canceled', 'unavailable')
        {where_extra}
        GROUP BY pc.category_name_en
        """
    )

    skus = pd.read_sql_query(sku_query, engine, params=params)
    cats = pd.read_sql_query(cat_query, engine, params=params)

    return {
        "total_active_skus": int(len(skus)),
        "skus_with_at_least_50_units": int((skus["total_units"] >= 50).sum()),
        "skus_with_at_least_100_units": int((skus["total_units"] >= 100).sum()),
        "median_sku_active_days": float(skus["active_days"].median()) if not skus.empty else 0.0,
        "total_active_categories": int(len(cats)),
        "categories_with_at_least_1000_units": int((cats["total_units"] >= 1000).sum()),
        "categories_with_at_least_300_active_days": int((cats["active_days"] >= 300).sum()),
    }
