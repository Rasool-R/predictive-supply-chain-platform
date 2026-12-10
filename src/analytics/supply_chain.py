"""Real supplier (seller) delivery reliability, lead-time variability, and risk scoring."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from typing import Any

import numpy as np
import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine

from src.analytics.sales import DEFAULT_ACTIVE_END, DEFAULT_ACTIVE_START


def _date_clause(
    start_date: date | None,
    end_date: date | None,
) -> tuple[str, dict[str, Any]]:
    clauses: list[str] = []
    params: dict[str, Any] = {}
    if start_date is not None:
        clauses.append("o.order_purchase_timestamp >= :start_ts")
        params["start_ts"] = datetime.combine(start_date, time.min)
    if end_date is not None:
        clauses.append("o.order_purchase_timestamp < :end_ts_excl")
        params["end_ts_excl"] = datetime.combine(end_date + timedelta(days=1), time.min)
    return (" AND ".join(clauses), params)


def classify_supplier_risk(
    otd_rate_pct: float,
    avg_lead_time_days: float,
    std_lead_time_days: float,
) -> tuple[str, float]:
    """Compute transparent supplier reliability score (0-100) and risk tier."""
    otd_penalty = max(0.0, 100.0 - otd_rate_pct) * 1.5
    lead_penalty = max(0.0, avg_lead_time_days - 10.0) * 1.5
    var_penalty = max(0.0, std_lead_time_days - 5.0) * 2.0

    risk_score = round(min(100.0, otd_penalty + lead_penalty + var_penalty), 2)
    if otd_rate_pct < 85.0 or risk_score >= 45.0:
        return "HIGH", risk_score
    if otd_rate_pct < 92.0 or risk_score >= 22.0:
        return "MEDIUM", risk_score
    return "LOW", risk_score


def get_supplier_performance(
    engine: Engine,
    start_date: date | None = DEFAULT_ACTIVE_START,
    end_date: date | None = DEFAULT_ACTIVE_END,
    min_delivered_orders: int = 20,
    limit: int | None = None,
) -> pd.DataFrame:
    """Evaluate observed supplier delivery KPIs and risk tiers from real Olist orders."""
    date_sql, params = _date_clause(start_date, end_date)
    where_extra = f"AND {date_sql}" if date_sql else ""
    params["min_orders"] = min_delivered_orders

    query = text(
        f"""
        WITH seller_orders AS (
            SELECT DISTINCT
                oi.seller_id,
                s.state AS seller_state,
                o.order_id,
                o.delivery_lead_time_days::FLOAT AS lead_time_days,
                o.delivery_delay_days::FLOAT AS delay_days,
                SUM(oi.price)::FLOAT AS order_seller_revenue,
                COUNT(*)::INT AS order_units
            FROM orders o
            INNER JOIN order_items oi ON o.order_id = oi.order_id
            INNER JOIN sellers s ON oi.seller_id = s.seller_id
            WHERE o.order_status = 'delivered'
              AND o.delivery_lead_time_days IS NOT NULL
              AND o.delivery_delay_days IS NOT NULL
            {where_extra}
            GROUP BY
                oi.seller_id,
                s.state,
                o.order_id,
                o.delivery_lead_time_days,
                o.delivery_delay_days
        )
        SELECT
            seller_id,
            seller_state,
            COUNT(*)::INT AS delivered_orders,
            SUM(order_units)::INT AS units_fulfilled,
            SUM(order_seller_revenue)::FLOAT AS net_revenue,
            AVG(lead_time_days)::FLOAT AS avg_lead_time_days,
            PERCENTILE_CONT(0.5) WITHIN GROUP (
                ORDER BY lead_time_days
            )::FLOAT AS median_lead_time_days,
            COALESCE(STDDEV_SAMP(lead_time_days), 0.0)::FLOAT AS std_lead_time_days,
            AVG(CASE WHEN delay_days <= 0 THEN 100.0 ELSE 0.0 END)::FLOAT AS otd_rate_pct,
            AVG(CASE WHEN delay_days > 0 THEN delay_days END)::FLOAT AS avg_late_delay_days,
            SUM(CASE WHEN delay_days > 0 THEN 1 ELSE 0 END)::INT AS late_orders
        FROM seller_orders
        GROUP BY seller_id, seller_state
        HAVING COUNT(*) >= :min_orders
        ORDER BY delivered_orders DESC
        """
    )

    df = pd.read_sql_query(query, engine, params=params)
    if df.empty:
        return df

    df["avg_late_delay_days"] = df["avg_late_delay_days"].fillna(0.0)
    df["late_rate_pct"] = (df["late_orders"] / df["delivered_orders"] * 100.0).round(2)

    for col in (
        "net_revenue",
        "avg_lead_time_days",
        "median_lead_time_days",
        "std_lead_time_days",
        "otd_rate_pct",
        "avg_late_delay_days",
    ):
        df[col] = df[col].round(2)

    tiers: list[str] = []
    scores: list[float] = []
    for row in df.itertuples(index=False):
        tier, score = classify_supplier_risk(
            float(row.otd_rate_pct),
            float(row.avg_lead_time_days),
            float(row.std_lead_time_days),
        )
        tiers.append(tier)
        scores.append(score)

    df["risk_tier"] = tiers
    df["risk_score"] = scores
    df["data_provenance"] = "observed_real"

    if limit is not None:
        return df.head(limit).reset_index(drop=True)
    return df.reset_index(drop=True)


def get_supply_chain_risk_summary(
    engine: Engine,
    start_date: date | None = DEFAULT_ACTIVE_START,
    end_date: date | None = DEFAULT_ACTIVE_END,
    min_delivered_orders: int = 20,
) -> dict[str, Any]:
    """Aggregate network-wide supplier performance and risk distribution."""
    suppliers = get_supplier_performance(
        engine,
        start_date=start_date,
        end_date=end_date,
        min_delivered_orders=min_delivered_orders,
    )
    if suppliers.empty:
        return {
            "evaluated_suppliers": 0,
            "weighted_otd_rate_pct": 0.0,
            "avg_lead_time_days": 0.0,
            "avg_lead_time_std_days": 0.0,
            "high_risk_suppliers": 0,
            "medium_risk_suppliers": 0,
            "low_risk_suppliers": 0,
            "data_provenance": "observed_real",
        }

    total_orders = float(suppliers["delivered_orders"].sum())
    weighted_otd = float(
        np.average(suppliers["otd_rate_pct"], weights=suppliers["delivered_orders"])
    )
    weighted_lead = float(
        np.average(suppliers["avg_lead_time_days"], weights=suppliers["delivered_orders"])
    )
    weighted_std = float(
        np.average(suppliers["std_lead_time_days"], weights=suppliers["delivered_orders"])
    )

    tier_counts = suppliers["risk_tier"].value_counts().to_dict()
    return {
        "evaluated_suppliers": int(len(suppliers)),
        "total_delivered_orders": int(total_orders),
        "weighted_otd_rate_pct": round(weighted_otd, 2),
        "avg_lead_time_days": round(weighted_lead, 2),
        "avg_lead_time_std_days": round(weighted_std, 2),
        "high_risk_suppliers": int(tier_counts.get("HIGH", 0)),
        "medium_risk_suppliers": int(tier_counts.get("MEDIUM", 0)),
        "low_risk_suppliers": int(tier_counts.get("LOW", 0)),
        "data_provenance": "observed_real",
    }


def get_product_primary_suppliers(
    engine: Engine,
    product_ids: list[str],
    start_date: date | None = DEFAULT_ACTIVE_START,
    end_date: date | None = DEFAULT_ACTIVE_END,
) -> pd.DataFrame:
    """Resolve each product's primary fulfilling seller and real observed lead-time parameters."""
    if not product_ids:
        return pd.DataFrame()

    date_sql, params = _date_clause(start_date, end_date)
    where_extra = f"AND {date_sql}" if date_sql else ""
    params["product_ids"] = product_ids

    query = text(
        f"""
        WITH product_seller_counts AS (
            SELECT
                oi.product_id,
                oi.seller_id,
                COUNT(*)::INT AS units_supplied,
                ROW_NUMBER() OVER (
                    PARTITION BY oi.product_id
                    ORDER BY COUNT(*) DESC, oi.seller_id ASC
                ) AS rn
            FROM orders o
            INNER JOIN order_items oi ON o.order_id = oi.order_id
            WHERE o.order_status NOT IN ('canceled', 'unavailable')
              AND oi.product_id = ANY(:product_ids)
            {where_extra}
            GROUP BY oi.product_id, oi.seller_id
        ),
        primary_sellers AS (
            SELECT product_id, seller_id
            FROM product_seller_counts
            WHERE rn = 1
        ),
        seller_lead_stats AS (
            SELECT
                oi.seller_id,
                COUNT(DISTINCT o.order_id)::INT AS seller_delivered_orders,
                AVG(o.delivery_lead_time_days)::FLOAT AS avg_lead_time_days,
                COALESCE(STDDEV_SAMP(o.delivery_lead_time_days), 0.0)::FLOAT AS std_lead_time_days,
                AVG(
                    CASE WHEN o.delivery_delay_days <= 0 THEN 100.0 ELSE 0.0 END
                )::FLOAT AS otd_rate_pct
            FROM orders o
            INNER JOIN order_items oi ON o.order_id = oi.order_id
            WHERE o.order_status = 'delivered'
              AND o.delivery_lead_time_days IS NOT NULL
              AND o.delivery_delay_days IS NOT NULL
            {where_extra}
            GROUP BY oi.seller_id
        ),
        global_fallback AS (
            SELECT
                AVG(delivery_lead_time_days)::FLOAT AS global_avg_lt,
                STDDEV_SAMP(delivery_lead_time_days)::FLOAT AS global_std_lt,
                AVG(CASE WHEN delivery_delay_days <= 0 THEN 100.0 ELSE 0.0 END)::FLOAT AS global_otd
            FROM orders
            WHERE order_status = 'delivered'
              AND delivery_lead_time_days IS NOT NULL
              AND delivery_delay_days IS NOT NULL
        )
        SELECT
            ps.product_id,
            ps.seller_id,
            s.state AS seller_state,
            COALESCE(sls.seller_delivered_orders, 0)::INT AS seller_delivered_orders,
            ROUND(
                COALESCE(sls.avg_lead_time_days, gf.global_avg_lt)::NUMERIC, 2
            )::FLOAT AS avg_lead_time_days,
            ROUND(
                COALESCE(sls.std_lead_time_days, gf.global_std_lt)::NUMERIC, 2
            )::FLOAT AS std_lead_time_days,
            ROUND(
                COALESCE(sls.otd_rate_pct, gf.global_otd)::NUMERIC, 2
            )::FLOAT AS otd_rate_pct
        FROM primary_sellers ps
        INNER JOIN sellers s ON ps.seller_id = s.seller_id
        LEFT JOIN seller_lead_stats sls ON ps.seller_id = sls.seller_id
        CROSS JOIN global_fallback gf
        """
    )

    return pd.read_sql_query(query, engine, params=params)
