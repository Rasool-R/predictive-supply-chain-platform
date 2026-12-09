"""SQL-backed sales analytics, trend, seasonality, product, category, and regional queries."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from typing import Any, Literal

import numpy as np
import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine

Granularity = Literal["day", "week", "month"]
ALLOWED_GRANULARITIES: set[str] = {"day", "week", "month"}
DEFAULT_ACTIVE_START = date(2017, 1, 1)
DEFAULT_ACTIVE_END = date(2018, 8, 31)


def _build_date_filter(
    start_date: date | None,
    end_date: date | None,
    column: str = "o.order_purchase_timestamp",
) -> tuple[str, dict[str, Any]]:
    """Build index-friendly SQL date predicates and bind parameters."""
    clauses: list[str] = []
    params: dict[str, Any] = {}

    if start_date is not None:
        clauses.append(f"{column} >= :start_ts")
        params["start_ts"] = datetime.combine(start_date, time.min)

    if end_date is not None:
        clauses.append(f"{column} < :end_ts_excl")
        params["end_ts_excl"] = datetime.combine(end_date + timedelta(days=1), time.min)

    return (" AND ".join(clauses), params)


def compute_period_growth(series: pd.Series) -> pd.Series:
    """Compute period-over-period percentage growth, returning NaN when prior value is zero."""
    prev = series.shift(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        growth = np.where((prev.notna()) & (prev != 0), ((series - prev) / prev) * 100.0, np.nan)
    return pd.Series(growth, index=series.index, dtype="float64").round(2)


def compute_pareto_shares(values: pd.Series) -> tuple[pd.Series, pd.Series]:
    """Compute percentage contribution and cumulative Pareto share."""
    total = float(values.sum())
    if total <= 0:
        zeros = pd.Series(0.0, index=values.index, dtype="float64")
        return zeros, zeros
    share = (values / total * 100.0).round(2)
    cumulative = (values.cumsum() / total * 100.0).round(2)
    return share, cumulative


def get_sales_overview(
    engine: Engine,
    start_date: date | None = DEFAULT_ACTIVE_START,
    end_date: date | None = DEFAULT_ACTIVE_END,
) -> dict[str, Any]:
    """Compute headline sales KPIs excluding canceled and unavailable orders."""
    date_sql, params = _build_date_filter(start_date, end_date)
    where_extra = f"AND {date_sql}" if date_sql else ""

    query = text(
        f"""
        SELECT
            COALESCE(SUM(oi.price), 0)::FLOAT AS net_revenue,
            COALESCE(SUM(oi.freight_value), 0)::FLOAT AS total_freight,
            COALESCE(SUM(oi.price + oi.freight_value), 0)::FLOAT AS gmv,
            COUNT(DISTINCT o.order_id)::INT AS order_count,
            COUNT(*)::INT AS unit_volume,
            COUNT(DISTINCT c.customer_unique_id)::INT AS unique_customers,
            COUNT(DISTINCT oi.product_id)::INT AS active_products
        FROM orders o
        INNER JOIN order_items oi ON o.order_id = oi.order_id
        INNER JOIN customers c ON o.customer_id = c.customer_id
        WHERE o.order_status NOT IN ('canceled', 'unavailable')
        {where_extra}
        """
    )

    with engine.connect() as conn:
        row = conn.execute(query, params).mappings().one()

    order_count = int(row["order_count"])
    net_revenue = round(float(row["net_revenue"]), 2)
    total_freight = round(float(row["total_freight"]), 2)
    gmv = round(float(row["gmv"]), 2)
    unit_volume = int(row["unit_volume"])

    aov = round(net_revenue / order_count, 2) if order_count > 0 else 0.0
    avg_items_per_order = round(unit_volume / order_count, 2) if order_count > 0 else 0.0

    return {
        "start_date": str(start_date) if start_date else None,
        "end_date": str(end_date) if end_date else None,
        "net_revenue": net_revenue,
        "total_freight": total_freight,
        "gmv": gmv,
        "order_count": order_count,
        "unit_volume": unit_volume,
        "unique_customers": int(row["unique_customers"]),
        "active_products": int(row["active_products"]),
        "aov": aov,
        "avg_items_per_order": avg_items_per_order,
    }


def get_revenue_trends(
    engine: Engine,
    granularity: Granularity = "month",
    start_date: date | None = DEFAULT_ACTIVE_START,
    end_date: date | None = DEFAULT_ACTIVE_END,
) -> pd.DataFrame:
    """Compute time-series sales metrics and period-over-period growth."""
    if granularity not in ALLOWED_GRANULARITIES:
        raise ValueError(f"Unsupported granularity '{granularity}'. Allowed: {sorted(ALLOWED_GRANULARITIES)}")

    date_sql, params = _build_date_filter(start_date, end_date)
    where_extra = f"AND {date_sql}" if date_sql else ""

    query = text(
        f"""
        SELECT
            DATE_TRUNC('{granularity}', o.order_purchase_timestamp)::DATE AS period_start,
            COALESCE(SUM(oi.price), 0)::FLOAT AS net_revenue,
            COALESCE(SUM(oi.price + oi.freight_value), 0)::FLOAT AS gmv,
            COUNT(DISTINCT o.order_id)::INT AS order_count,
            COUNT(*)::INT AS unit_volume
        FROM orders o
        INNER JOIN order_items oi ON o.order_id = oi.order_id
        WHERE o.order_status NOT IN ('canceled', 'unavailable')
        {where_extra}
        GROUP BY 1
        ORDER BY 1 ASC
        """
    )

    df = pd.read_sql_query(query, engine, params=params)
    if df.empty:
        return df

    df["net_revenue"] = df["net_revenue"].round(2)
    df["gmv"] = df["gmv"].round(2)
    df["aov"] = np.where(df["order_count"] > 0, (df["net_revenue"] / df["order_count"]).round(2), 0.0)
    df["revenue_growth_pct"] = compute_period_growth(df["net_revenue"])
    df["order_growth_pct"] = compute_period_growth(df["order_count"].astype(float))
    return df


def get_seasonality_profile(
    engine: Engine,
    start_date: date | None = DEFAULT_ACTIVE_START,
    end_date: date | None = DEFAULT_ACTIVE_END,
) -> dict[str, pd.DataFrame]:
    """Analyze day-of-week, month-of-year, and holiday vs. non-holiday demand patterns."""
    date_sql, params = _build_date_filter(start_date, end_date)
    where_extra = f"AND {date_sql}" if date_sql else ""

    daily_query = text(
        f"""
        WITH daily_sales AS (
            SELECT
                o.order_purchase_timestamp::DATE AS sale_date,
                COALESCE(SUM(oi.price), 0)::FLOAT AS net_revenue,
                COUNT(DISTINCT o.order_id)::INT AS order_count,
                COUNT(*)::INT AS unit_volume
            FROM orders o
            INNER JOIN order_items oi ON o.order_id = oi.order_id
            WHERE o.order_status NOT IN ('canceled', 'unavailable')
            {where_extra}
            GROUP BY 1
        )
        SELECT
            c.calendar_date,
            c.day_of_week,
            c.month,
            c.is_weekend,
            c.is_holiday,
            COALESCE(d.net_revenue, 0.0)::FLOAT AS net_revenue,
            COALESCE(d.order_count, 0)::INT AS order_count,
            COALESCE(d.unit_volume, 0)::INT AS unit_volume
        FROM calendar_dates c
        LEFT JOIN daily_sales d ON c.calendar_date = d.sale_date
        WHERE c.calendar_date >= COALESCE(
            CAST(:start_ts AS DATE), (SELECT MIN(sale_date) FROM daily_sales)
        )
          AND c.calendar_date < COALESCE(
            CAST(:end_ts_excl AS DATE), (SELECT MAX(sale_date) + 1 FROM daily_sales)
        )
        ORDER BY c.calendar_date ASC
        """
    )

    params.setdefault("start_ts", None)
    params.setdefault("end_ts_excl", None)
    daily = pd.read_sql_query(daily_query, engine, params=params)

    dow_names = {1: "Mon", 2: "Tue", 3: "Wed", 4: "Thu", 5: "Fri", 6: "Sat", 7: "Sun"}
    by_dow = (
        daily.groupby("day_of_week", as_index=False)
        .agg(
            avg_daily_revenue=("net_revenue", "mean"),
            avg_daily_orders=("order_count", "mean"),
            avg_daily_units=("unit_volume", "mean"),
            days_observed=("calendar_date", "count"),
        )
        .sort_values("day_of_week")
    )
    by_dow["day_name"] = by_dow["day_of_week"].map(dow_names)
    by_dow[["avg_daily_revenue", "avg_daily_orders", "avg_daily_units"]] = by_dow[
        ["avg_daily_revenue", "avg_daily_orders", "avg_daily_units"]
    ].round(2)

    by_month = (
        daily.groupby("month", as_index=False)
        .agg(
            avg_daily_revenue=("net_revenue", "mean"),
            avg_daily_orders=("order_count", "mean"),
            avg_daily_units=("unit_volume", "mean"),
            days_observed=("calendar_date", "count"),
        )
        .sort_values("month")
    )
    by_month[["avg_daily_revenue", "avg_daily_orders", "avg_daily_units"]] = by_month[
        ["avg_daily_revenue", "avg_daily_orders", "avg_daily_units"]
    ].round(2)

    by_holiday = daily.groupby("is_holiday", as_index=False).agg(
        avg_daily_revenue=("net_revenue", "mean"),
        avg_daily_orders=("order_count", "mean"),
        avg_daily_units=("unit_volume", "mean"),
        days_observed=("calendar_date", "count"),
    )
    by_holiday[["avg_daily_revenue", "avg_daily_orders", "avg_daily_units"]] = by_holiday[
        ["avg_daily_revenue", "avg_daily_orders", "avg_daily_units"]
    ].round(2)

    return {
        "day_of_week": by_dow,
        "month_of_year": by_month,
        "holiday_vs_regular": by_holiday,
    }


def get_category_performance(
    engine: Engine,
    start_date: date | None = DEFAULT_ACTIVE_START,
    end_date: date | None = DEFAULT_ACTIVE_END,
    limit: int | None = 20,
) -> pd.DataFrame:
    """Rank product categories by net revenue with Pareto share and recent-half growth."""
    date_sql, params = _build_date_filter(start_date, end_date)
    where_extra = f"AND {date_sql}" if date_sql else ""

    if start_date and end_date:
        midpoint = start_date + (end_date - start_date) // 2
    else:
        midpoint = date(2017, 11, 1)
    params["mid_ts"] = datetime.combine(midpoint, time.min)

    query = text(
        f"""
        SELECT
            pc.category_name_en AS category,
            COALESCE(SUM(oi.price), 0)::FLOAT AS net_revenue,
            COUNT(DISTINCT o.order_id)::INT AS order_count,
            COUNT(*)::INT AS unit_volume,
            COUNT(DISTINCT oi.product_id)::INT AS product_count,
            COALESCE(
                SUM(CASE WHEN o.order_purchase_timestamp < :mid_ts THEN oi.price ELSE 0 END), 0
            )::FLOAT AS first_half_revenue,
            COALESCE(
                SUM(CASE WHEN o.order_purchase_timestamp >= :mid_ts THEN oi.price ELSE 0 END), 0
            )::FLOAT AS second_half_revenue
        FROM orders o
        INNER JOIN order_items oi ON o.order_id = oi.order_id
        INNER JOIN products p ON oi.product_id = p.product_id
        INNER JOIN product_categories pc ON p.category_name_pt = pc.category_name_pt
        WHERE o.order_status NOT IN ('canceled', 'unavailable')
        {where_extra}
        GROUP BY pc.category_name_en
        ORDER BY net_revenue DESC
        """
    )

    df = pd.read_sql_query(query, engine, params=params)
    if df.empty:
        return df

    df["net_revenue"] = df["net_revenue"].round(2)
    df["avg_unit_price"] = (df["net_revenue"] / df["unit_volume"]).round(2)
    share, cum_share = compute_pareto_shares(df["net_revenue"])
    df["revenue_share_pct"] = share
    df["cumulative_share_pct"] = cum_share
    df["half_period_growth_pct"] = np.where(
        df["first_half_revenue"] > 0,
        ((df["second_half_revenue"] - df["first_half_revenue"]) / df["first_half_revenue"] * 100.0).round(2),
        np.nan,
    )

    if limit is not None:
        return df.head(limit).reset_index(drop=True)
    return df.reset_index(drop=True)


def get_product_ranking(
    engine: Engine,
    start_date: date | None = DEFAULT_ACTIVE_START,
    end_date: date | None = DEFAULT_ACTIVE_END,
    category: str | None = None,
    limit: int = 20,
) -> pd.DataFrame:
    """Rank individual products (SKUs) by net revenue and unit volume."""
    date_sql, params = _build_date_filter(start_date, end_date)
    clauses = ["o.order_status NOT IN ('canceled', 'unavailable')"]
    if date_sql:
        clauses.append(date_sql)
    if category:
        clauses.append("pc.category_name_en = :category")
        params["category"] = category

    params["limit"] = limit
    where_clause = " AND ".join(clauses)

    query = text(
        f"""
        WITH product_totals AS (
            SELECT
                oi.product_id,
                pc.category_name_en AS category,
                COALESCE(SUM(oi.price), 0)::FLOAT AS net_revenue,
                COUNT(DISTINCT o.order_id)::INT AS order_count,
                COUNT(*)::INT AS unit_volume,
                AVG(oi.price)::FLOAT AS avg_price
            FROM orders o
            INNER JOIN order_items oi ON o.order_id = oi.order_id
            INNER JOIN products p ON oi.product_id = p.product_id
            INNER JOIN product_categories pc ON p.category_name_pt = pc.category_name_pt
            WHERE {where_clause}
            GROUP BY oi.product_id, pc.category_name_en
        ),
        grand_total AS (
            SELECT NULLIF(SUM(net_revenue), 0) AS total_rev FROM product_totals
        )
        SELECT
            pt.product_id,
            pt.category,
            ROUND(pt.net_revenue::NUMERIC, 2)::FLOAT AS net_revenue,
            pt.order_count,
            pt.unit_volume,
            ROUND(pt.avg_price::NUMERIC, 2)::FLOAT AS avg_price,
            ROUND(((pt.net_revenue / gt.total_rev) * 100.0)::NUMERIC, 4)::FLOAT AS revenue_share_pct
        FROM product_totals pt
        CROSS JOIN grand_total gt
        ORDER BY pt.net_revenue DESC
        LIMIT :limit
        """
    )

    return pd.read_sql_query(query, engine, params=params)


def get_regional_sales(
    engine: Engine,
    start_date: date | None = DEFAULT_ACTIVE_START,
    end_date: date | None = DEFAULT_ACTIVE_END,
) -> pd.DataFrame:
    """Aggregate sales and fulfillment performance by Brazilian state."""
    date_sql, params = _build_date_filter(start_date, end_date)
    where_extra = f"AND {date_sql}" if date_sql else ""

    query = text(
        f"""
        SELECT
            c.state,
            COALESCE(SUM(oi.price), 0)::FLOAT AS net_revenue,
            COALESCE(SUM(oi.freight_value), 0)::FLOAT AS total_freight,
            COUNT(DISTINCT o.order_id)::INT AS order_count,
            COUNT(*)::INT AS unit_volume,
            COUNT(DISTINCT c.customer_unique_id)::INT AS unique_customers,
            AVG(
                CASE WHEN o.order_status = 'delivered' THEN o.delivery_lead_time_days END
            )::FLOAT AS avg_lead_time_days,
            AVG(
                CASE
                    WHEN o.order_status = 'delivered' AND o.delivery_delay_days IS NOT NULL
                    THEN CASE WHEN o.delivery_delay_days <= 0 THEN 100.0 ELSE 0.0 END
                END
            )::FLOAT AS otd_rate_pct
        FROM orders o
        INNER JOIN order_items oi ON o.order_id = oi.order_id
        INNER JOIN customers c ON o.customer_id = c.customer_id
        WHERE o.order_status NOT IN ('canceled', 'unavailable')
        {where_extra}
        GROUP BY c.state
        ORDER BY net_revenue DESC
        """
    )

    df = pd.read_sql_query(query, engine, params=params)
    if df.empty:
        return df

    df["net_revenue"] = df["net_revenue"].round(2)
    df["total_freight"] = df["total_freight"].round(2)
    df["aov"] = (df["net_revenue"] / df["order_count"]).round(2)
    df["avg_lead_time_days"] = df["avg_lead_time_days"].round(2)
    df["otd_rate_pct"] = df["otd_rate_pct"].round(2)
    share, cum_share = compute_pareto_shares(df["net_revenue"])
    df["revenue_share_pct"] = share
    df["cumulative_share_pct"] = cum_share
    return df
