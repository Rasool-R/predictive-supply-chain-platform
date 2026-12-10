"""Explainable inventory optimization, risk scoring, and purchasing recommendation engine."""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from datetime import date, datetime, time, timedelta
from pathlib import Path
from statistics import NormalDist
from typing import Any

import numpy as np
import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine

from src.analytics.sales import DEFAULT_ACTIVE_END, DEFAULT_ACTIVE_START
from src.analytics.supply_chain import get_product_primary_suppliers
from src.analytics.synthetic_inventory import SYNTHETIC_SOURCE_LABEL

DEFAULT_FORECAST_PATHS: tuple[Path, ...] = (
    Path("data/processed/patchtst_28d_forecasts.parquet"),
    Path("data/processed/xgboost_28d_forecasts.parquet"),
)


@dataclass
class InventoryPolicyConfig:
    """Transparent configurable policy parameters for inventory calculations."""

    service_level: float = 0.95
    review_cycle_days: int = 14
    overstock_high_dos_days: float = 90.0
    overstock_medium_dos_days: float = 60.0
    overstock_rop_multiplier: float = 2.5


def compute_safety_stock(
    expected_daily_demand: float,
    demand_std_daily: float,
    avg_lead_time_days: float,
    lead_time_std_days: float = 0.0,
    service_level: float = 0.95,
) -> float:
    """Compute Safety Stock incorporating demand and supplier lead-time variability."""
    if not (0.5 <= service_level < 1.0):
        raise ValueError("service_level must be in [0.5, 1.0).")
    if expected_daily_demand < 0 or demand_std_daily < 0:
        raise ValueError("Demand statistics must be non-negative.")
    if avg_lead_time_days < 0 or lead_time_std_days < 0:
        raise ValueError("Lead-time parameters must be non-negative.")

    if avg_lead_time_days == 0 or (demand_std_daily == 0 and lead_time_std_days == 0):
        return 0.0

    z_value = NormalDist().inv_cdf(service_level)
    variance = (avg_lead_time_days * (demand_std_daily**2)) + (
        (expected_daily_demand**2) * (lead_time_std_days**2)
    )
    return round(float(z_value * math.sqrt(variance)), 2)


def compute_reorder_point(
    expected_daily_demand: float,
    avg_lead_time_days: float,
    safety_stock: float,
) -> float:
    """Compute Reorder Point: ROP = (d_bar * L_bar) + SS."""
    if expected_daily_demand < 0 or avg_lead_time_days < 0 or safety_stock < 0:
        raise ValueError("Inputs to compute_reorder_point must be non-negative.")
    return round(float((expected_daily_demand * avg_lead_time_days) + safety_stock), 2)


def evaluate_sku_inventory_policy(
    product_id: str,
    category: str,
    evaluation_date: str,
    on_hand_qty: int,
    incoming_qty: int,
    reserved_qty: int,
    expected_daily_demand: float,
    demand_std_daily: float,
    avg_lead_time_days: float,
    lead_time_std_days: float,
    forecast_model_name: str,
    forecast_horizon_days: int = 28,
    avg_inventory_30d: float | None = None,
    units_sold_30d: int = 0,
    stockout_rate_30d_pct: float = 0.0,
    data_provenance: str = SYNTHETIC_SOURCE_LABEL,
    policy: InventoryPolicyConfig | None = None,
) -> dict[str, Any]:
    """Execute transparent 6-step inventory risk and purchase recommendation logic."""
    cfg = policy or InventoryPolicyConfig()

    # Step 1 & 2: Demand forecast and expected consumption during lead time
    lead_time_demand = round(expected_daily_demand * avg_lead_time_days, 2)

    # Step 3: Current stock & incoming orders -> Inventory Position
    inventory_position = int(on_hand_qty + incoming_qty - reserved_qty)

    # Step 4: Safety Stock and Reorder Point using supplier lead-time stats
    safety_stock = compute_safety_stock(
        expected_daily_demand=expected_daily_demand,
        demand_std_daily=demand_std_daily,
        avg_lead_time_days=avg_lead_time_days,
        lead_time_std_days=lead_time_std_days,
        service_level=cfg.service_level,
    )
    reorder_point = compute_reorder_point(
        expected_daily_demand=expected_daily_demand,
        avg_lead_time_days=avg_lead_time_days,
        safety_stock=safety_stock,
    )

    days_of_supply = (
        round(on_hand_qty / expected_daily_demand, 1)
        if expected_daily_demand > 1e-6
        else None
    )
    avg_inv = avg_inventory_30d if avg_inventory_30d is not None else float(on_hand_qty)
    dio_days = (
        round(avg_inv / expected_daily_demand, 1)
        if expected_daily_demand > 1e-6
        else None
    )
    annualized_turnover = (
        round((units_sold_30d * (365.0 / 30.0)) / avg_inv, 2)
        if avg_inv > 0
        else None
    )

    # Step 5: Risk classification
    if on_hand_qty <= 0 or inventory_position <= lead_time_demand:
        stockout_risk = "HIGH"
    elif inventory_position <= reorder_point:
        stockout_risk = "MEDIUM"
    else:
        stockout_risk = "LOW"

    if (
        days_of_supply is not None
        and days_of_supply > cfg.overstock_high_dos_days
        and inventory_position > cfg.overstock_rop_multiplier * max(reorder_point, 1.0)
    ):
        overstock_risk = "HIGH"
    elif days_of_supply is not None and days_of_supply > cfg.overstock_medium_dos_days:
        overstock_risk = "MEDIUM"
    else:
        overstock_risk = "LOW"

    # Step 6: Explainable purchasing recommendation
    target_stock_level = reorder_point + (expected_daily_demand * cfg.review_cycle_days)
    if stockout_risk in ("HIGH", "MEDIUM"):
        recommended_action = "REORDER"
        recommended_order_qty = max(1, int(math.ceil(target_stock_level - inventory_position)))
        explanation = (
            f"Inventory position ({inventory_position} units = {on_hand_qty} on-hand + "
            f"{incoming_qty} incoming - {reserved_qty} reserved) is at or below Reorder Point "
            f"({reorder_point:.1f} units = {lead_time_demand:.1f} lead-time demand + "
            f"{safety_stock:.1f} safety stock at {cfg.service_level * 100:.0f}% service level). "
            f"Recommend ordering {recommended_order_qty} units to reach target stock "
            f"({target_stock_level:.1f} units)."
        )
    elif overstock_risk == "HIGH":
        recommended_action = "REDUCE_ORDER"
        recommended_order_qty = 0
        explanation = (
            f"Current on-hand stock ({on_hand_qty} units) represents {days_of_supply:.1f} days "
            f"of supply (> {cfg.overstock_high_dos_days:.0f}d threshold) and inventory position "
            f"({inventory_position}) exceeds {cfg.overstock_rop_multiplier:.1f}x Reorder Point "
            f"({reorder_point:.1f}). Halt replenishment and prioritize sell-through."
        )
    else:
        recommended_action = "HOLD"
        recommended_order_qty = 0
        dos_str = f"{days_of_supply:.1f} days" if days_of_supply is not None else "N/A"
        explanation = (
            f"Inventory position ({inventory_position} units) safely exceeds Reorder Point "
            f"({reorder_point:.1f} units) with {dos_str} of supply on hand. No immediate order."
        )

    return {
        "product_id": product_id,
        "category": category,
        "evaluation_date": evaluation_date,
        "data_provenance": data_provenance,
        "inventory_position": {
            "on_hand_qty": int(on_hand_qty),
            "incoming_qty": int(incoming_qty),
            "reserved_qty": int(reserved_qty),
            "net_inventory_position": inventory_position,
        },
        "forecast_summary": {
            "model_name": forecast_model_name,
            "expected_daily_demand": round(expected_daily_demand, 4),
            "demand_std_daily": round(demand_std_daily, 4),
            "expected_lead_time_consumption": lead_time_demand,
            "horizon_days": int(forecast_horizon_days),
        },
        "lead_time_summary": {
            "avg_lead_time_days": round(avg_lead_time_days, 2),
            "lead_time_std_days": round(lead_time_std_days, 2),
            "target_service_level": cfg.service_level,
        },
        "computed_thresholds": {
            "safety_stock": safety_stock,
            "reorder_point": reorder_point,
            "days_of_supply": days_of_supply,
            "dio_days": dio_days,
            "annualized_turnover": annualized_turnover,
            "stockout_rate_30d_pct": round(stockout_rate_30d_pct, 2),
        },
        "risk_classification": {
            "stockout_risk": stockout_risk,
            "overstock_risk": overstock_risk,
        },
        "recommended_action": recommended_action,
        "recommended_order_qty": recommended_order_qty,
        "explanation": explanation,
        "policy_assumptions": asdict(cfg),
    }


def _load_category_forecast_summary(
    forecast_path: Path | None = None,
) -> tuple[dict[str, dict[str, float]], str]:
    """Load forecasted category daily demand mean and std from saved forecast artifacts."""
    candidates = [forecast_path] if forecast_path is not None else list(DEFAULT_FORECAST_PATHS)
    chosen: Path | None = next((p for p in candidates if p is not None and p.exists()), None)
    if chosen is None:
        return {}, "TrailingHistoricalMean_90d"

    df = pd.read_parquet(chosen)
    if df.empty:
        return {}, "TrailingHistoricalMean_90d"

    model_name = str(df["model_name"].iloc[0]) if "model_name" in df.columns else chosen.stem
    summary: dict[str, dict[str, float]] = {}
    for sid, grp in df.groupby("series_id"):
        vals = grp["y_pred"].to_numpy(dtype=float)
        summary[str(sid)] = {
            "mean_daily": float(np.mean(vals)),
            "std_daily": float(np.std(vals, ddof=0)),
        }
    return summary, model_name


def compute_inventory_intelligence(
    engine: Engine,
    forecast_path: Path | None = None,
    policy: InventoryPolicyConfig | None = None,
    end_date: date = DEFAULT_ACTIVE_END,
) -> dict[str, Any]:
    """Combine forecasts, real supplier lead times, and synthetic stock into SKU recommendations."""
    cfg = policy or InventoryPolicyConfig()
    cat_forecasts, forecast_model_name = _load_category_forecast_summary(forecast_path)

    # 1. Load latest synthetic snapshot + 30-day stockout & average stock stats
    snap_query = text(
        """
        WITH latest_date AS (
            SELECT MAX(snapshot_date) AS max_dt FROM synthetic_inventory_snapshots
        ),
        latest_snap AS (
            SELECT
                s.snapshot_date,
                s.product_id,
                s.on_hand_qty,
                s.incoming_qty,
                s.reserved_qty,
                s.data_source_type
            FROM synthetic_inventory_snapshots s
            INNER JOIN latest_date ld ON s.snapshot_date = ld.max_dt
        ),
        hist_snap AS (
            SELECT
                product_id,
                AVG(on_hand_qty)::FLOAT AS avg_inventory_30d,
                AVG(CASE WHEN on_hand_qty = 0 THEN 100.0 ELSE 0.0 END)::FLOAT AS stockout_rate_30d_pct
            FROM synthetic_inventory_snapshots
            GROUP BY product_id
        )
        SELECT
            ls.snapshot_date,
            ls.product_id,
            pc.category_name_en AS category,
            ls.on_hand_qty,
            ls.incoming_qty,
            ls.reserved_qty,
            ls.data_source_type,
            hs.avg_inventory_30d,
            hs.stockout_rate_30d_pct
        FROM latest_snap ls
        INNER JOIN hist_snap hs ON ls.product_id = hs.product_id
        INNER JOIN products p ON ls.product_id = p.product_id
        INNER JOIN product_categories pc ON p.category_name_pt = pc.category_name_pt
        ORDER BY ls.product_id ASC
        """
    )
    snapshots = pd.read_sql_query(snap_query, engine)
    if snapshots.empty:
        return {"overview": {}, "sku_table": pd.DataFrame(), "recommendations": []}

    product_ids = snapshots["product_id"].tolist()
    suppliers = get_product_primary_suppliers(engine, product_ids=product_ids)

    # 2. Compute real 90-day and 30-day SKU demand & category demand share from PostgreSQL
    start_90d = end_date - timedelta(days=89)
    start_30d = end_date - timedelta(days=29)
    params = {
        "start_90d_ts": datetime.combine(start_90d, time.min),
        "start_30d_ts": datetime.combine(start_30d, time.min),
        "end_ts_excl": datetime.combine(end_date + timedelta(days=1), time.min),
        "active_start_ts": datetime.combine(DEFAULT_ACTIVE_START, time.min),
        "product_ids": product_ids,
    }

    sku_daily_query = text(
        """
        SELECT
            oi.product_id,
            o.order_purchase_timestamp::DATE AS sale_date,
            COUNT(*)::FLOAT AS units
        FROM orders o
        INNER JOIN order_items oi ON o.order_id = oi.order_id
        WHERE o.order_status NOT IN ('canceled', 'unavailable')
          AND o.order_purchase_timestamp >= :start_90d_ts
          AND o.order_purchase_timestamp < :end_ts_excl
          AND oi.product_id = ANY(:product_ids)
        GROUP BY oi.product_id, o.order_purchase_timestamp::DATE
        """
    )
    sku_daily = pd.read_sql_query(sku_daily_query, engine, params=params)

    cat_90d_query = text(
        """
        SELECT
            pc.category_name_en AS category,
            COUNT(*)::FLOAT AS cat_units_90d
        FROM orders o
        INNER JOIN order_items oi ON o.order_id = oi.order_id
        INNER JOIN products p ON oi.product_id = p.product_id
        INNER JOIN product_categories pc ON p.category_name_pt = pc.category_name_pt
        WHERE o.order_status NOT IN ('canceled', 'unavailable')
          AND o.order_purchase_timestamp >= :start_90d_ts
          AND o.order_purchase_timestamp < :end_ts_excl
        GROUP BY pc.category_name_en
        """
    )
    cat_90d = pd.read_sql_query(cat_90d_query, engine, params=params)
    cat_90d_map = dict(zip(cat_90d["category"], cat_90d["cat_units_90d"]))

    # Compute exact 90-day daily mean & std (including zero-sale days) and 30-day unit volume
    sku_stats: dict[str, dict[str, float]] = {}
    for pid in product_ids:
        sub = sku_daily.loc[sku_daily["product_id"] == pid]
        total_90d = float(sub["units"].sum()) if not sub.empty else 0.0
        mean_90d = total_90d / 90.0
        if not sub.empty:
            sum_sq = float((sub["units"] ** 2).sum())
            var_90d = max(0.0, (sum_sq / 90.0) - (mean_90d**2))
            std_90d = math.sqrt(var_90d)
            sub_dates = pd.to_datetime(sub["sale_date"]).dt.date
            units_30d = int(sub.loc[sub_dates >= start_30d, "units"].sum())
        else:
            std_90d = 0.0
            units_30d = 0

        sku_stats[pid] = {
            "total_90d": total_90d,
            "mean_90d": mean_90d,
            "std_90d": std_90d,
            "units_30d": float(units_30d),
        }

    merged = snapshots.merge(suppliers, on="product_id", how="inner")

    recommendations: list[dict[str, Any]] = []
    flat_rows: list[dict[str, Any]] = []

    for row in merged.itertuples(index=False):
        pid = str(row.product_id)
        cat = str(row.category)
        stats = sku_stats[pid]

        # Scale category-level ML forecast by observed 90-day SKU share inside category
        cat_fc = cat_forecasts.get(cat)
        cat_total_90d = float(cat_90d_map.get(cat, 0.0))
        if cat_fc is not None and cat_total_90d > 0 and stats["total_90d"] > 0:
            sku_share = stats["total_90d"] / cat_total_90d
            expected_daily = max(0.05, cat_fc["mean_daily"] * sku_share)
            demand_std = max(stats["std_90d"], cat_fc["std_daily"] * sku_share)
            model_used = f"{forecast_model_name} (SKU share={sku_share:.4f})"
        else:
            expected_daily = max(0.05, stats["mean_90d"])
            demand_std = max(0.05, stats["std_90d"])
            model_used = "TrailingHistoricalMean_90d"

        rec = evaluate_sku_inventory_policy(
            product_id=pid,
            category=cat,
            evaluation_date=str(row.snapshot_date),
            on_hand_qty=int(row.on_hand_qty),
            incoming_qty=int(row.incoming_qty),
            reserved_qty=int(row.reserved_qty),
            expected_daily_demand=expected_daily,
            demand_std_daily=demand_std,
            avg_lead_time_days=float(row.avg_lead_time_days),
            lead_time_std_days=float(row.std_lead_time_days),
            forecast_model_name=model_used,
            forecast_horizon_days=28,
            avg_inventory_30d=float(row.avg_inventory_30d),
            units_sold_30d=int(stats["units_30d"]),
            stockout_rate_30d_pct=float(row.stockout_rate_30d_pct),
            data_provenance=str(row.data_source_type),
            policy=cfg,
        )
        recommendations.append(rec)

        flat_rows.append(
            {
                "product_id": pid,
                "category": cat,
                "seller_id": str(row.seller_id),
                "on_hand_qty": int(row.on_hand_qty),
                "incoming_qty": int(row.incoming_qty),
                "inventory_position": rec["inventory_position"]["net_inventory_position"],
                "expected_daily_demand": rec["forecast_summary"]["expected_daily_demand"],
                "avg_lead_time_days": rec["lead_time_summary"]["avg_lead_time_days"],
                "safety_stock": rec["computed_thresholds"]["safety_stock"],
                "reorder_point": rec["computed_thresholds"]["reorder_point"],
                "days_of_supply": rec["computed_thresholds"]["days_of_supply"],
                "dio_days": rec["computed_thresholds"]["dio_days"],
                "annualized_turnover": rec["computed_thresholds"]["annualized_turnover"],
                "stockout_rate_30d_pct": rec["computed_thresholds"]["stockout_rate_30d_pct"],
                "stockout_risk": rec["risk_classification"]["stockout_risk"],
                "overstock_risk": rec["risk_classification"]["overstock_risk"],
                "recommended_action": rec["recommended_action"],
                "recommended_order_qty": rec["recommended_order_qty"],
                "data_provenance": str(row.data_source_type),
            }
        )

    sku_table = pd.DataFrame(flat_rows)
    stockout_counts = sku_table["stockout_risk"].value_counts().to_dict()
    overstock_counts = sku_table["overstock_risk"].value_counts().to_dict()
    action_counts = sku_table["recommended_action"].value_counts().to_dict()

    overview = {
        "evaluation_date": str(merged["snapshot_date"].iloc[0]),
        "tracked_skus": int(len(sku_table)),
        "total_on_hand_units": int(sku_table["on_hand_qty"].sum()),
        "total_incoming_units": int(sku_table["incoming_qty"].sum()),
        "avg_days_of_supply": round(float(sku_table["days_of_supply"].dropna().mean()), 2),
        "avg_dio_days": round(float(sku_table["dio_days"].dropna().mean()), 2),
        "avg_annualized_turnover": round(
            float(sku_table["annualized_turnover"].dropna().mean()), 2
        ),
        "avg_stockout_rate_30d_pct": round(float(sku_table["stockout_rate_30d_pct"].mean()), 2),
        "high_stockout_risk_skus": int(stockout_counts.get("HIGH", 0)),
        "medium_stockout_risk_skus": int(stockout_counts.get("MEDIUM", 0)),
        "high_overstock_risk_skus": int(overstock_counts.get("HIGH", 0)),
        "reorder_recommendations": int(action_counts.get("REORDER", 0)),
        "reduce_order_recommendations": int(action_counts.get("REDUCE_ORDER", 0)),
        "hold_recommendations": int(action_counts.get("HOLD", 0)),
        "total_recommended_reorder_units": int(sku_table["recommended_order_qty"].sum()),
        "forecast_model_source": forecast_model_name,
        "inventory_data_provenance": SYNTHETIC_SOURCE_LABEL,
        "supplier_data_provenance": "observed_real",
    }

    return {
        "overview": overview,
        "sku_table": sku_table,
        "recommendations": recommendations,
    }
