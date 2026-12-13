"""Domain service layer orchestrating repositories, validation, pagination, and contracts."""

from __future__ import annotations

from datetime import date
from typing import Any

import numpy as np
import pandas as pd

from src.analytics.sales import DEFAULT_ACTIVE_END, DEFAULT_ACTIVE_START, Granularity
from src.api.exceptions import InvalidQueryError, ResourceNotFoundError
from src.api.repositories import (
    DatabaseAnalyticsRepository,
    MLArtifactRepository,
    df_to_records,
)
from src.api.schemas import PaginationMeta
from src.ml.forecasting.evaluation import compute_forecast_metrics


def _validate_date_range(start_date: date | None, end_date: date | None) -> None:
    if start_date is not None and end_date is not None and start_date > end_date:
        raise InvalidQueryError("start_date must be less than or equal to end_date.")


def _paginate_list(
    items: list[dict[str, Any]],
    limit: int,
    offset: int,
) -> tuple[list[dict[str, Any]], PaginationMeta]:
    total = len(items)
    sliced = items[offset : offset + limit]
    meta = PaginationMeta(
        total=total,
        limit=limit,
        offset=offset,
        has_more=(offset + limit) < total,
    )
    return sliced, meta


class SalesService:
    """Service layer for observed sales analytics endpoints."""

    def __init__(self, db_repo: DatabaseAnalyticsRepository) -> None:
        self.db_repo = db_repo

    def get_overview(
        self,
        start_date: date | None = DEFAULT_ACTIVE_START,
        end_date: date | None = DEFAULT_ACTIVE_END,
    ) -> dict[str, Any]:
        _validate_date_range(start_date, end_date)
        return self.db_repo.sales_overview(start_date=start_date, end_date=end_date)

    def get_trends(
        self,
        granularity: Granularity = "month",
        start_date: date | None = DEFAULT_ACTIVE_START,
        end_date: date | None = DEFAULT_ACTIVE_END,
    ) -> dict[str, Any]:
        _validate_date_range(start_date, end_date)
        df = self.db_repo.sales_trends(
            granularity=granularity, start_date=start_date, end_date=end_date
        )
        return {
            "granularity": granularity,
            "start_date": str(start_date) if start_date else None,
            "end_date": str(end_date) if end_date else None,
            "points": df_to_records(df),
        }

    def get_seasonality(
        self,
        start_date: date | None = DEFAULT_ACTIVE_START,
        end_date: date | None = DEFAULT_ACTIVE_END,
    ) -> dict[str, Any]:
        _validate_date_range(start_date, end_date)
        prof = self.db_repo.sales_seasonality(start_date=start_date, end_date=end_date)
        return {
            "day_of_week": df_to_records(prof["day_of_week"]),
            "month_of_year": df_to_records(prof["month_of_year"]),
            "holiday_vs_regular": df_to_records(prof["holiday_vs_regular"]),
        }

    def get_categories(
        self,
        start_date: date | None = DEFAULT_ACTIVE_START,
        end_date: date | None = DEFAULT_ACTIVE_END,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[dict[str, Any]], PaginationMeta]:
        _validate_date_range(start_date, end_date)
        df = self.db_repo.sales_categories(start_date=start_date, end_date=end_date)
        return _paginate_list(df_to_records(df), limit=limit, offset=offset)

    def get_products(
        self,
        start_date: date | None = DEFAULT_ACTIVE_START,
        end_date: date | None = DEFAULT_ACTIVE_END,
        category: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[dict[str, Any]], PaginationMeta]:
        _validate_date_range(start_date, end_date)
        fetch_cap = max(offset + limit, 100)
        df = self.db_repo.sales_products(
            start_date=start_date,
            end_date=end_date,
            category=category,
            limit=fetch_cap,
        )
        return _paginate_list(df_to_records(df), limit=limit, offset=offset)

    def get_regions(
        self,
        start_date: date | None = DEFAULT_ACTIVE_START,
        end_date: date | None = DEFAULT_ACTIVE_END,
        limit: int = 30,
        offset: int = 0,
    ) -> tuple[list[dict[str, Any]], PaginationMeta]:
        _validate_date_range(start_date, end_date)
        df = self.db_repo.sales_regions(start_date=start_date, end_date=end_date)
        return _paginate_list(df_to_records(df), limit=limit, offset=offset)


class CustomerService:
    """Service layer for RFM segmentation, clustering, cohorts, and retention endpoints."""

    def __init__(self, db_repo: DatabaseAnalyticsRepository) -> None:
        self.db_repo = db_repo

    def get_metrics(
        self,
        start_date: date | None = DEFAULT_ACTIVE_START,
        end_date: date | None = DEFAULT_ACTIVE_END,
    ) -> dict[str, Any]:
        _validate_date_range(start_date, end_date)
        return self.db_repo.customer_clv_feasibility(start_date=start_date, end_date=end_date)

    def get_segments(
        self,
        start_date: date | None = DEFAULT_ACTIVE_START,
        end_date: date | None = DEFAULT_ACTIVE_END,
        include_clustering: bool = False,
    ) -> dict[str, Any]:
        _validate_date_range(start_date, end_date)
        rfm_summary = df_to_records(
            self.db_repo.customer_rfm_summary(start_date=start_date, end_date=end_date)
        )
        payload: dict[str, Any] = {"rfm_segments": rfm_summary}
        if include_clustering:
            cl = self.db_repo.customer_clustering(start_date=start_date, end_date=end_date)
            payload["clustering_selected_k"] = int(cl["selected_k"])
            payload["clustering_benchmarks"] = df_to_records(cl["benchmarks"])
            payload["cluster_profiles"] = df_to_records(cl["cluster_profiles"])
        return payload

    def get_cohorts(
        self,
        start_date: date | None = DEFAULT_ACTIVE_START,
        end_date: date | None = DEFAULT_ACTIVE_END,
        max_periods: int = 12,
    ) -> dict[str, Any]:
        _validate_date_range(start_date, end_date)
        res = self.db_repo.customer_cohorts(
            start_date=start_date, end_date=end_date, max_periods=max_periods
        )
        return {
            "max_periods": max_periods,
            "records": df_to_records(res["long"]),
        }

    def get_retention(
        self,
        start_date: date | None = DEFAULT_ACTIVE_START,
        end_date: date | None = DEFAULT_ACTIVE_END,
        inactive_threshold_days: int = 180,
        limit: int = 25,
    ) -> dict[str, Any]:
        _validate_date_range(start_date, end_date)
        metrics = self.db_repo.customer_clv_feasibility(start_date=start_date, end_date=end_date)
        at_risk = self.db_repo.declining_customers(
            start_date=start_date,
            end_date=end_date,
            inactive_threshold_days=inactive_threshold_days,
            limit=limit,
        )
        return {
            "repeat_rate_pct": metrics["repeat_rate_pct"],
            "inactive_threshold_days": inactive_threshold_days,
            "at_risk_customers": df_to_records(at_risk),
        }


class ForecastingService:
    """Read-only inference service serving persisted demand forecasts and backtest metrics."""

    def __init__(
        self,
        db_repo: DatabaseAnalyticsRepository,
        artifact_repo: MLArtifactRepository,
    ) -> None:
        self.db_repo = db_repo
        self.artifact_repo = artifact_repo

    def list_models(self) -> dict[str, Any]:
        avail = self.artifact_repo.artifact_availability()
        oof = self.artifact_repo.load_oof_backtest()
        cat_oof = oof.loc[oof["series_type"] == "category"]

        models_info: list[dict[str, Any]] = []
        for model_name, grp in cat_oof.groupby("model_name", sort=False):
            metrics = compute_forecast_metrics(
                y_true=grp["y_true"].to_numpy(),
                y_pred=grp["y_pred"].to_numpy(),
            )
            models_info.append(
                {
                    "model_name": str(model_name),
                    "has_forward_artifact": (
                        avail["patchtst_forecasts"]
                        if model_name == "PatchTST"
                        else avail["xgboost_forecasts"]
                        if model_name == "XGBoost"
                        else False
                    ),
                    "category_wape_pct": metrics["wape_pct"],
                    "category_mae": metrics["mae"],
                    "category_bias_pct": metrics["bias_pct"],
                }
            )

        models_info.sort(key=lambda m: m["category_wape_pct"] or 999.0)
        primary_df = self.artifact_repo.load_forecasts("PatchTST")
        available_series = sorted(primary_df["series_id"].unique().tolist())

        return {
            "models": models_info,
            "available_series": available_series,
        }

    def get_evaluation(self) -> dict[str, Any]:
        oof = self.artifact_repo.load_oof_backtest()

        cat_oof = oof.loc[oof["series_type"] == "category"]
        cat_rows: list[dict[str, Any]] = []
        for model_name, grp in cat_oof.groupby("model_name", sort=False):
            per_series_mase = []
            for _, sgrp in grp.groupby("series_id"):
                denom = float(sgrp["mase_denom"].iloc[0])
                per_series_mase.append(
                    float(np.mean(np.abs(sgrp["y_true"] - sgrp["y_pred"]))) / denom
                )
            has_intervals = grp["lower_90"].notna().all()
            metrics = compute_forecast_metrics(
                y_true=grp["y_true"].to_numpy(),
                y_pred=grp["y_pred"].to_numpy(),
                lower=grp["lower_90"].to_numpy() if has_intervals else None,
                upper=grp["upper_90"].to_numpy() if has_intervals else None,
            )
            metrics["mase"] = round(float(np.mean(per_series_mase)), 4)
            cat_rows.append({"model_name": str(model_name), **metrics})
        cat_df = pd.DataFrame(cat_rows).sort_values("wape_pct", ascending=True)

        mkt_oof = oof.loc[oof["series_type"] == "marketplace"]
        mkt_rows: list[dict[str, Any]] = []
        for model_name, grp in mkt_oof.groupby("model_name", sort=False):
            denom = float(grp["mase_denom"].iloc[0])
            has_intervals = grp["lower_90"].notna().all()
            metrics = compute_forecast_metrics(
                y_true=grp["y_true"].to_numpy(),
                y_pred=grp["y_pred"].to_numpy(),
                mase_denom=denom,
                lower=grp["lower_90"].to_numpy() if has_intervals else None,
                upper=grp["upper_90"].to_numpy() if has_intervals else None,
            )
            mkt_rows.append({"model_name": str(model_name), **metrics})
        mkt_df = pd.DataFrame(mkt_rows).sort_values("wape_pct", ascending=True)

        horizon_rows: list[dict[str, Any]] = []
        for (model_name, bucket), grp in cat_oof.groupby(
            ["model_name", "horizon_bucket"], sort=False
        ):
            metrics = compute_forecast_metrics(
                y_true=grp["y_true"].to_numpy(),
                y_pred=grp["y_pred"].to_numpy(),
            )
            horizon_rows.append(
                {
                    "model_name": str(model_name),
                    "horizon_bucket": str(bucket),
                    "mae": metrics["mae"],
                    "rmse": metrics["rmse"],
                    "wape_pct": metrics["wape_pct"],
                    "bias_pct": metrics["bias_pct"],
                }
            )
        horizon_df = pd.DataFrame(horizon_rows)

        return {
            "category_benchmark": df_to_records(cat_df),
            "marketplace_benchmark": df_to_records(mkt_df),
            "horizon_breakdown": df_to_records(horizon_df),
        }

    def list_forecasts(
        self,
        model_name: str = "PatchTST",
        series_id: str | None = None,
        horizon_days: int = 28,
        limit: int = 100,
        offset: int = 0,
    ) -> tuple[list[dict[str, Any]], PaginationMeta]:
        df = self.artifact_repo.load_forecasts(model_name=model_name)
        df = df.loc[df["horizon_step"] <= horizon_days].copy()
        if series_id is not None:
            df = df.loc[df["series_id"] == series_id].copy()
        df = df.sort_values(["series_id", "date"])
        return _paginate_list(df_to_records(df), limit=limit, offset=offset)

    def get_target_forecast(
        self,
        target_id: str,
        model_name: str = "PatchTST",
        horizon_days: int = 28,
        lookback_days: int = 90,
    ) -> dict[str, Any]:
        df = self.artifact_repo.load_forecasts(model_name=model_name)
        available = set(df["series_id"].unique())

        if target_id in available:
            target_type = "marketplace" if target_id == "ALL_MARKETPLACE" else "category"
            resolved_series = target_id
            scale_factor = 1.0
        else:
            prod_info = self.db_repo.resolve_product_category_and_share(target_id)
            if prod_info is None:
                raise ResourceNotFoundError(
                    f"Target '{target_id}' is neither a forecasted series nor a known product_id."
                )
            target_type = "product"
            category = prod_info["category"]
            if category in available and prod_info["category_share"] > 0:
                resolved_series = category
                scale_factor = float(prod_info["category_share"])
            else:
                resolved_series = "ALL_MARKETPLACE"
                scale_factor = max(0.0005, float(prod_info["sku_90d_units"]) / 22000.0)

        sub = (
            df.loc[(df["series_id"] == resolved_series) & (df["horizon_step"] <= horizon_days)]
            .sort_values("date")
            .copy()
        )
        for col in ("y_pred", "lower_90", "upper_90"):
            if col in sub.columns:
                sub[col] = (sub[col] * scale_factor).round(3)

        hist_df = self.db_repo.historical_daily_demand(
            series_id=target_id,
            target_type=target_type,
            lookback_days=lookback_days,
        )

        return {
            "target_id": target_id,
            "target_type": target_type,
            "resolved_series_id": resolved_series,
            "model_name": str(sub["model_name"].iloc[0]) if not sub.empty else model_name,
            "scale_factor": round(scale_factor, 6),
            "historical": df_to_records(hist_df),
            "forecast": df_to_records(
                sub[["date", "horizon_step", "y_pred", "lower_90", "upper_90"]]
            ),
        }


class InventoryService:
    """Service layer exposing explainable inventory metrics, risks, and recommendations."""

    def __init__(
        self,
        db_repo: DatabaseAnalyticsRepository,
        artifact_repo: MLArtifactRepository,
    ) -> None:
        self.db_repo = db_repo
        self.artifact_repo = artifact_repo
        self._cached_intel: dict[str, Any] | None = None

    def _get_inventory_bundle(self) -> dict[str, Any]:
        if self._cached_intel is not None:
            return self._cached_intel

        recs = self.artifact_repo.load_inventory_recommendations()
        sku_df = self.artifact_repo.load_inventory_sku_table()
        if recs is not None and sku_df is not None and not sku_df.empty:
            stockout_counts = sku_df["stockout_risk"].value_counts().to_dict()
            overstock_counts = sku_df["overstock_risk"].value_counts().to_dict()
            action_counts = sku_df["recommended_action"].value_counts().to_dict()
            overview = {
                "evaluation_date": str(recs[0]["evaluation_date"]),
                "tracked_skus": int(len(sku_df)),
                "total_on_hand_units": int(sku_df["on_hand_qty"].sum()),
                "total_incoming_units": int(sku_df["incoming_qty"].sum()),
                "avg_days_of_supply": round(float(sku_df["days_of_supply"].dropna().mean()), 2),
                "avg_dio_days": round(float(sku_df["dio_days"].dropna().mean()), 2),
                "avg_annualized_turnover": round(
                    float(sku_df["annualized_turnover"].dropna().mean()), 2
                ),
                "avg_stockout_rate_30d_pct": round(
                    float(sku_df["stockout_rate_30d_pct"].mean()), 2
                ),
                "high_stockout_risk_skus": int(stockout_counts.get("HIGH", 0)),
                "medium_stockout_risk_skus": int(stockout_counts.get("MEDIUM", 0)),
                "high_overstock_risk_skus": int(overstock_counts.get("HIGH", 0)),
                "reorder_recommendations": int(action_counts.get("REORDER", 0)),
                "reduce_order_recommendations": int(action_counts.get("REDUCE_ORDER", 0)),
                "hold_recommendations": int(action_counts.get("HOLD", 0)),
                "total_recommended_reorder_units": int(sku_df["recommended_order_qty"].sum()),
                "inventory_data_provenance": "synthetic_simulation",
                "supplier_data_provenance": "observed_real",
            }
            self._cached_intel = {
                "overview": overview,
                "sku_table": sku_df,
                "recommendations": recs,
            }
            return self._cached_intel

        self._cached_intel = self.db_repo.inventory_intelligence()
        return self._cached_intel

    def get_overview(self) -> dict[str, Any]:
        return self._get_inventory_bundle()["overview"]

    def get_risks(
        self,
        stockout_risk: str | None = None,
        overstock_risk: str | None = None,
        category: str | None = None,
        limit: int = 25,
        offset: int = 0,
    ) -> tuple[list[dict[str, Any]], PaginationMeta]:
        df = self._get_inventory_bundle()["sku_table"].copy()
        if stockout_risk:
            df = df.loc[df["stockout_risk"] == stockout_risk.upper()]
        if overstock_risk:
            df = df.loc[df["overstock_risk"] == overstock_risk.upper()]
        if category:
            df = df.loc[df["category"] == category]

        risk_rank = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}
        df["_sort_key"] = df["stockout_risk"].map(risk_rank).fillna(3)
        df = df.sort_values(["_sort_key", "recommended_order_qty"], ascending=[True, False]).drop(
            columns=["_sort_key"]
        )
        return _paginate_list(df_to_records(df), limit=limit, offset=offset)

    def get_recommendations(
        self,
        action: str | None = None,
        category: str | None = None,
        limit: int = 25,
        offset: int = 0,
    ) -> tuple[list[dict[str, Any]], PaginationMeta]:
        recs = list(self._get_inventory_bundle()["recommendations"])
        if action:
            action_upper = action.upper()
            recs = [r for r in recs if r["recommended_action"] == action_upper]
        if category:
            recs = [r for r in recs if r["category"] == category]
        recs.sort(key=lambda r: r["recommended_order_qty"], reverse=True)
        return _paginate_list(recs, limit=limit, offset=offset)

    def get_product_detail(self, product_id: str) -> dict[str, Any]:
        recs = self._get_inventory_bundle()["recommendations"]
        for rec in recs:
            if rec["product_id"] == product_id:
                return rec
        raise ResourceNotFoundError(
            f"Product '{product_id}' was not found in the tracked inventory portfolio."
        )


class SupplyChainService:
    """Service layer for observed supplier reliability and delivery risk endpoints."""

    def __init__(self, db_repo: DatabaseAnalyticsRepository) -> None:
        self.db_repo = db_repo

    def list_suppliers(
        self,
        start_date: date | None = DEFAULT_ACTIVE_START,
        end_date: date | None = DEFAULT_ACTIVE_END,
        min_delivered_orders: int = 20,
        risk_tier: str | None = None,
        limit: int = 25,
        offset: int = 0,
    ) -> tuple[list[dict[str, Any]], PaginationMeta]:
        _validate_date_range(start_date, end_date)
        df = self.db_repo.supplier_performance(
            start_date=start_date,
            end_date=end_date,
            min_delivered_orders=min_delivered_orders,
        )
        if risk_tier:
            df = df.loc[df["risk_tier"] == risk_tier.upper()]
        return _paginate_list(df_to_records(df), limit=limit, offset=offset)

    def get_risks(
        self,
        start_date: date | None = DEFAULT_ACTIVE_START,
        end_date: date | None = DEFAULT_ACTIVE_END,
        min_delivered_orders: int = 20,
        limit: int = 15,
    ) -> dict[str, Any]:
        _validate_date_range(start_date, end_date)
        summary = self.db_repo.supply_chain_risk_summary(
            start_date=start_date,
            end_date=end_date,
            min_delivered_orders=min_delivered_orders,
        )
        suppliers = self.db_repo.supplier_performance(
            start_date=start_date,
            end_date=end_date,
            min_delivered_orders=min_delivered_orders,
        )
        high_risk = (
            suppliers.loc[suppliers["risk_tier"] == "HIGH"]
            .sort_values(["risk_score", "delivered_orders"], ascending=[False, False])
            .head(limit)
        )
        return {
            "summary": summary,
            "high_risk_suppliers": df_to_records(high_risk),
        }


class AnomalyService:
    """Service layer exposing investigation-trigger anomalies across operational domains."""

    def __init__(self, artifact_repo: MLArtifactRepository) -> None:
        self.artifact_repo = artifact_repo

    def get_summary(self) -> dict[str, Any]:
        return self.artifact_repo.load_anomalies_summary()

    def list_anomalies(
        self,
        domain: str = "all",
        severity: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[dict[str, Any]], PaginationMeta, str]:
        valid_domains = {"all", "demand", "orders", "inventory"}
        if domain not in valid_domains:
            raise InvalidQueryError(
                f"Invalid domain '{domain}'. Allowed values: {sorted(valid_domains)}."
            )

        selected = ["demand", "orders", "inventory"] if domain == "all" else [domain]
        unified: list[dict[str, Any]] = []

        for dom in selected:
            df = self.artifact_repo.load_anomaly_table(dom)
            if severity and not df.empty:
                df = df.loc[df["severity"] == severity.upper()]
            for rec in df_to_records(df):
                if dom == "demand":
                    event_date = rec.get("date")
                    entity_id = rec.get("series_id")
                    score = abs(float(rec.get("z_score") or 0.0))
                elif dom == "orders":
                    event_date = rec.get("order_date")
                    entity_id = rec.get("order_id")
                    score = float(rec.get("anomaly_score") or 0.0)
                else:
                    event_date = rec.get("snapshot_date")
                    entity_id = rec.get("product_id")
                    score = abs(float(rec.get("robust_z") or 0.0))

                unified.append(
                    {
                        "domain": dom,
                        "event_date": event_date,
                        "entity_id": entity_id,
                        "anomaly_type": rec.get("anomaly_type"),
                        "severity": rec.get("severity"),
                        "score": round(score, 4),
                        "status": rec.get("status", "investigation_trigger"),
                        "detection_method": rec.get("detection_method"),
                        "data_provenance": rec.get("data_provenance"),
                        "explanation": rec.get("explanation"),
                        "details": rec,
                    }
                )

        sev_rank = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}
        unified.sort(key=lambda r: (sev_rank.get(str(r["severity"]), 3), -float(r["score"])))

        provenance = (
            "synthetic_simulation"
            if domain == "inventory"
            else "observed_real"
            if domain in ("demand", "orders")
            else "mixed(observed_real,synthetic_simulation)"
        )
        paged, meta = _paginate_list(unified, limit=limit, offset=offset)
        return paged, meta, provenance


class MonitoringService:
    """Service layer exposing MLOps data quality, drift, degradation, and registry status."""

    def __init__(self, artifact_repo: MLArtifactRepository) -> None:
        self.artifact_repo = artifact_repo

    def get_status(self) -> dict[str, Any]:
        return self.artifact_repo.load_monitoring_report()

    def get_drift_series(
        self,
        drift_level: str | None = None,
        limit: int = 25,
        offset: int = 0,
    ) -> tuple[list[dict[str, Any]], PaginationMeta]:
        report = self.artifact_repo.load_monitoring_report()
        records = list(report.get("data_drift", {}).get("series_drift", []))
        if drift_level:
            target = drift_level.upper()
            records = [r for r in records if str(r.get("drift_level", "")).upper() == target]
        return _paginate_list(records, limit=limit, offset=offset)
