"""Data access repositories separating PostgreSQL queries and offline ML artifacts."""

from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine

from src.analytics.customers import (
    compute_cohort_retention,
    compute_customer_rfm,
    evaluate_clv_feasibility,
    identify_declining_customers,
    run_customer_clustering,
    summarize_rfm_segments,
)
from src.analytics.inventory import compute_inventory_intelligence
from src.analytics.sales import (
    DEFAULT_ACTIVE_END,
    DEFAULT_ACTIVE_START,
    Granularity,
    get_category_performance,
    get_product_ranking,
    get_regional_sales,
    get_revenue_trends,
    get_sales_overview,
    get_seasonality_profile,
)
from src.analytics.supply_chain import (
    get_supplier_performance,
    get_supply_chain_risk_summary,
)
from src.api.exceptions import ArtifactUnavailableError


def sanitize_value(value: Any) -> Any:
    """Convert pandas/NumPy scalars, NaN/NaT, and dates to JSON-safe Python natives."""
    if value is None:
        return None
    if isinstance(value, (pd.Timestamp, datetime)):
        return value.strftime("%Y-%m-%d")
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, (bool, np.bool_)):
        return bool(value)
    if isinstance(value, np.integer):
        return int(value)
    if isinstance(value, (float, np.floating)):
        if np.isnan(value) or np.isinf(value):
            return None
        return float(value)
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    return value


def df_to_records(df: pd.DataFrame) -> list[dict[str, Any]]:
    """Serialize DataFrame rows into JSON-safe dictionaries with nulls for NaN values."""
    if df.empty:
        return []
    cols = list(df.columns)
    return [
        {col: sanitize_value(val) for col, val in zip(cols, row)}
        for row in df.itertuples(index=False, name=None)
    ]


class DatabaseAnalyticsRepository:
    """Repository wrapping parameterized SQLAlchemy analytics queries."""

    def __init__(self, engine: Engine) -> None:
        self.engine = engine
        self._rfm_cache: dict[tuple[date | None, date | None], pd.DataFrame] = {}
        self._cluster_cache: dict[tuple[date | None, date | None], dict[str, Any]] = {}

    def check_connection(self) -> bool:
        """Verify PostgreSQL connectivity via a lightweight probe query."""
        try:
            with self.engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return True
        except Exception:
            return False

    def sales_overview(self, start_date: date | None, end_date: date | None) -> dict[str, Any]:
        return get_sales_overview(self.engine, start_date=start_date, end_date=end_date)

    def sales_trends(
        self,
        granularity: Granularity,
        start_date: date | None,
        end_date: date | None,
    ) -> pd.DataFrame:
        return get_revenue_trends(
            self.engine,
            granularity=granularity,
            start_date=start_date,
            end_date=end_date,
        )

    def sales_seasonality(
        self, start_date: date | None, end_date: date | None
    ) -> dict[str, pd.DataFrame]:
        return get_seasonality_profile(self.engine, start_date=start_date, end_date=end_date)

    def sales_categories(
        self, start_date: date | None, end_date: date | None
    ) -> pd.DataFrame:
        return get_category_performance(
            self.engine, start_date=start_date, end_date=end_date, limit=None
        )

    def sales_products(
        self,
        start_date: date | None,
        end_date: date | None,
        category: str | None,
        limit: int,
    ) -> pd.DataFrame:
        return get_product_ranking(
            self.engine,
            start_date=start_date,
            end_date=end_date,
            category=category,
            limit=limit,
        )

    def sales_regions(self, start_date: date | None, end_date: date | None) -> pd.DataFrame:
        return get_regional_sales(self.engine, start_date=start_date, end_date=end_date)

    def customer_rfm(self, start_date: date | None, end_date: date | None) -> pd.DataFrame:
        key = (start_date, end_date)
        if key not in self._rfm_cache:
            self._rfm_cache[key] = compute_customer_rfm(
                self.engine, start_date=start_date, end_date=end_date
            )
        return self._rfm_cache[key]

    def customer_rfm_summary(
        self, start_date: date | None, end_date: date | None
    ) -> pd.DataFrame:
        return summarize_rfm_segments(self.customer_rfm(start_date, end_date))

    def customer_clv_feasibility(
        self, start_date: date | None, end_date: date | None
    ) -> dict[str, Any]:
        return evaluate_clv_feasibility(self.customer_rfm(start_date, end_date))

    def customer_clustering(
        self, start_date: date | None, end_date: date | None
    ) -> dict[str, Any]:
        key = (start_date, end_date)
        if key not in self._cluster_cache:
            rfm = self.customer_rfm(start_date, end_date)
            self._cluster_cache[key] = run_customer_clustering(rfm, k_candidates=(3, 4, 5))
        return self._cluster_cache[key]

    def customer_cohorts(
        self, start_date: date | None, end_date: date | None, max_periods: int
    ) -> dict[str, pd.DataFrame]:
        return compute_cohort_retention(
            self.engine,
            start_date=start_date,
            end_date=end_date,
            max_periods=max_periods,
        )

    def declining_customers(
        self,
        start_date: date | None,
        end_date: date | None,
        inactive_threshold_days: int,
        limit: int,
    ) -> pd.DataFrame:
        rfm = self.customer_rfm(start_date, end_date)
        return identify_declining_customers(
            rfm, inactive_threshold_days=inactive_threshold_days, limit=limit
        )

    def supplier_performance(
        self,
        start_date: date | None,
        end_date: date | None,
        min_delivered_orders: int,
    ) -> pd.DataFrame:
        return get_supplier_performance(
            self.engine,
            start_date=start_date,
            end_date=end_date,
            min_delivered_orders=min_delivered_orders,
            limit=None,
        )

    def supply_chain_risk_summary(
        self,
        start_date: date | None,
        end_date: date | None,
        min_delivered_orders: int,
    ) -> dict[str, Any]:
        return get_supply_chain_risk_summary(
            self.engine,
            start_date=start_date,
            end_date=end_date,
            min_delivered_orders=min_delivered_orders,
        )

    def inventory_intelligence(self) -> dict[str, Any]:
        return compute_inventory_intelligence(self.engine)

    def resolve_product_category_and_share(self, product_id: str) -> dict[str, Any] | None:
        """Look up a product's category and observed 90-day share inside that category."""
        query = text(
            """
            WITH prod AS (
                SELECT
                    p.product_id,
                    pc.category_name_en AS category
                FROM products p
                INNER JOIN product_categories pc ON p.category_name_pt = pc.category_name_pt
                WHERE p.product_id = :product_id
            ),
            sku_units AS (
                SELECT COUNT(*)::FLOAT AS sku_90d
                FROM orders o
                INNER JOIN order_items oi ON o.order_id = oi.order_id
                WHERE oi.product_id = :product_id
                  AND o.order_status NOT IN ('canceled', 'unavailable')
                  AND o.order_purchase_timestamp >= :start_90d
                  AND o.order_purchase_timestamp < :end_ts_excl
            ),
            cat_units AS (
                SELECT COUNT(*)::FLOAT AS cat_90d
                FROM orders o
                INNER JOIN order_items oi ON o.order_id = oi.order_id
                INNER JOIN products p ON oi.product_id = p.product_id
                INNER JOIN product_categories pc ON p.category_name_pt = pc.category_name_pt
                INNER JOIN prod pr ON pc.category_name_en = pr.category
                WHERE o.order_status NOT IN ('canceled', 'unavailable')
                  AND o.order_purchase_timestamp >= :start_90d
                  AND o.order_purchase_timestamp < :end_ts_excl
            )
            SELECT
                pr.product_id,
                pr.category,
                su.sku_90d,
                cu.cat_90d
            FROM prod pr
            CROSS JOIN sku_units su
            CROSS JOIN cat_units cu
            """
        )
        params = {
            "product_id": product_id,
            "start_90d": datetime(2018, 6, 3),
            "end_ts_excl": datetime(2018, 9, 1),
        }
        with self.engine.connect() as conn:
            row = conn.execute(query, params).mappings().first()
        if row is None:
            return None
        sku_90d = float(row["sku_90d"] or 0.0)
        cat_90d = float(row["cat_90d"] or 0.0)
        share = (sku_90d / cat_90d) if cat_90d > 0 else 0.0
        return {
            "product_id": str(row["product_id"]),
            "category": str(row["category"]),
            "sku_90d_units": sku_90d,
            "category_90d_units": cat_90d,
            "category_share": round(share, 6),
        }

    def historical_daily_demand(
        self,
        series_id: str,
        target_type: str,
        lookback_days: int = 90,
        end_date: date = DEFAULT_ACTIVE_END,
    ) -> pd.DataFrame:
        """Fetch recent historical daily demand for actual-vs-predicted chart context."""
        start_dt = max(
            DEFAULT_ACTIVE_START,
            date.fromordinal(end_date.toordinal() - lookback_days + 1),
        )
        params: dict[str, Any] = {
            "start_date": start_dt,
            "end_date": end_date,
            "start_ts": datetime.combine(start_dt, datetime.min.time()),
            "end_ts_excl": datetime.combine(
                date.fromordinal(end_date.toordinal() + 1), datetime.min.time()
            ),
        }

        if target_type == "marketplace":
            sales_cte = """
                SELECT
                    o.order_purchase_timestamp::DATE AS sale_date,
                    COUNT(*)::FLOAT AS actual_demand
                FROM orders o
                INNER JOIN order_items oi ON o.order_id = oi.order_id
                WHERE o.order_status NOT IN ('canceled', 'unavailable')
                  AND o.order_purchase_timestamp >= :start_ts
                  AND o.order_purchase_timestamp < :end_ts_excl
                GROUP BY 1
            """
        elif target_type == "category":
            params["series_id"] = series_id
            sales_cte = """
                SELECT
                    o.order_purchase_timestamp::DATE AS sale_date,
                    COUNT(*)::FLOAT AS actual_demand
                FROM orders o
                INNER JOIN order_items oi ON o.order_id = oi.order_id
                INNER JOIN products p ON oi.product_id = p.product_id
                INNER JOIN product_categories pc ON p.category_name_pt = pc.category_name_pt
                WHERE o.order_status NOT IN ('canceled', 'unavailable')
                  AND o.order_purchase_timestamp >= :start_ts
                  AND o.order_purchase_timestamp < :end_ts_excl
                  AND pc.category_name_en = :series_id
                GROUP BY 1
            """
        else:
            params["series_id"] = series_id
            sales_cte = """
                SELECT
                    o.order_purchase_timestamp::DATE AS sale_date,
                    COUNT(*)::FLOAT AS actual_demand
                FROM orders o
                INNER JOIN order_items oi ON o.order_id = oi.order_id
                WHERE o.order_status NOT IN ('canceled', 'unavailable')
                  AND o.order_purchase_timestamp >= :start_ts
                  AND o.order_purchase_timestamp < :end_ts_excl
                  AND oi.product_id = :series_id
                GROUP BY 1
            """

        query = text(
            f"""
            WITH daily_sales AS ({sales_cte})
            SELECT
                c.calendar_date AS date,
                COALESCE(d.actual_demand, 0.0)::FLOAT AS actual_demand
            FROM calendar_dates c
            LEFT JOIN daily_sales d ON c.calendar_date = d.sale_date
            WHERE c.calendar_date >= :start_date
              AND c.calendar_date <= :end_date
            ORDER BY c.calendar_date ASC
            """
        )
        return pd.read_sql_query(query, self.engine, params=params)


class MLArtifactRepository:
    """Read-only repository serving persisted forecasts, backtests, and anomaly outputs."""

    def __init__(self, processed_dir: Path) -> None:
        self.processed_dir = processed_dir

    def artifact_availability(self) -> dict[str, bool]:
        """Report presence of precomputed ML inference, anomaly, and monitoring artifacts."""
        expected = {
            "patchtst_forecasts": self.processed_dir / "patchtst_28d_forecasts.parquet",
            "xgboost_forecasts": self.processed_dir / "xgboost_28d_forecasts.parquet",
            "oof_backtest": self.processed_dir / "all_models_oof_backtest.parquet",
            "inventory_recommendations": self.processed_dir / "inventory_recommendations.json",
            "anomalies_summary": self.processed_dir / "anomalies_summary.json",
            "monitoring_report": self.processed_dir / "monitoring_report.json",
        }
        return {name: path.exists() for name, path in expected.items()}

    def load_forecasts(self, model_name: str = "PatchTST") -> pd.DataFrame:
        key = model_name.strip().lower()
        if key == "patchtst":
            path = self.processed_dir / "patchtst_28d_forecasts.parquet"
        elif key == "xgboost":
            path = self.processed_dir / "xgboost_28d_forecasts.parquet"
        else:
            raise ArtifactUnavailableError(
                f"Unsupported forecast model '{model_name}'. Available: PatchTST, XGBoost."
            )

        if not path.exists():
            raise ArtifactUnavailableError(
                f"Forecast artifact not found at '{path}'. Run offline forecasting pipeline first."
            )
        return pd.read_parquet(path)

    def load_oof_backtest(self) -> pd.DataFrame:
        combined = self.processed_dir / "all_models_oof_backtest.parquet"
        fallback = self.processed_dir / "forecasting_oof_backtest.parquet"
        target = combined if combined.exists() else fallback
        if not target.exists():
            raise ArtifactUnavailableError(
                "Forecasting backtest artifact not found. Run offline evaluation pipeline first."
            )
        return pd.read_parquet(target)

    def load_inventory_recommendations(self) -> list[dict[str, Any]] | None:
        path = self.processed_dir / "inventory_recommendations.json"
        if not path.exists():
            return None
        return json.loads(path.read_text(encoding="utf-8"))

    def load_inventory_sku_table(self) -> pd.DataFrame | None:
        path = self.processed_dir / "inventory_sku_risk.parquet"
        if not path.exists():
            return None
        return pd.read_parquet(path)

    def load_anomalies_summary(self) -> dict[str, Any]:
        path = self.processed_dir / "anomalies_summary.json"
        if not path.exists():
            raise ArtifactUnavailableError(
                "Anomaly summary artifact not found. Run anomaly detection pipeline first."
            )
        return json.loads(path.read_text(encoding="utf-8"))

    def load_anomaly_table(self, domain: str) -> pd.DataFrame:
        file_map = {
            "demand": "demand_anomalies.parquet",
            "orders": "order_anomalies.parquet",
            "inventory": "inventory_anomalies.parquet",
        }
        if domain not in file_map:
            raise ArtifactUnavailableError(f"Unknown anomaly domain '{domain}'.")
        path = self.processed_dir / file_map[domain]
        if not path.exists():
            raise ArtifactUnavailableError(
                f"Anomaly artifact '{path}' not found. Run anomaly detection pipeline first."
            )
        return pd.read_parquet(path)

    def load_monitoring_report(self) -> dict[str, Any]:
        path = self.processed_dir / "monitoring_report.json"
        if not path.exists():
            raise ArtifactUnavailableError(
                "Monitoring report artifact not found. Run MLOps monitoring pipeline first."
            )
        return json.loads(path.read_text(encoding="utf-8"))
