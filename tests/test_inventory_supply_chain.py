"""Unit and integration tests for supply chain analytics and inventory decision rules."""

from __future__ import annotations

import math
from statistics import NormalDist

import pytest

from src.analytics.inventory import (
    InventoryPolicyConfig,
    compute_inventory_intelligence,
    compute_reorder_point,
    compute_safety_stock,
    evaluate_sku_inventory_policy,
)
from src.analytics.supply_chain import (
    classify_supplier_risk,
    get_supplier_performance,
    get_supply_chain_risk_summary,
)
from src.analytics.synthetic_inventory import (
    SYNTHETIC_SOURCE_LABEL,
    populate_synthetic_inventory_in_postgres,
)
from src.db.session import engine


def test_safety_stock_and_rop_match_analytical_formulas() -> None:
    z_95 = NormalDist().inv_cdf(0.95)

    # Constant lead time (sigma_L = 0) -> z * sigma_d * sqrt(L)
    ss_const = compute_safety_stock(
        expected_daily_demand=10.0,
        demand_std_daily=3.0,
        avg_lead_time_days=9.0,
        lead_time_std_days=0.0,
        service_level=0.95,
    )
    assert ss_const == pytest.approx(z_95 * 3.0 * 3.0, abs=0.02)

    # Variable demand and lead time -> z * sqrt(L * sigma_d^2 + d^2 * sigma_L^2)
    ss_var = compute_safety_stock(
        expected_daily_demand=10.0,
        demand_std_daily=3.0,
        avg_lead_time_days=9.0,
        lead_time_std_days=2.0,
        service_level=0.95,
    )
    expected_var = z_95 * math.sqrt(9.0 * 9.0 + 100.0 * 4.0)
    assert ss_var == pytest.approx(expected_var, abs=0.02)

    rop = compute_reorder_point(10.0, 9.0, ss_var)
    assert rop == pytest.approx(90.0 + ss_var, abs=0.02)


def test_safety_stock_edge_cases_and_validation() -> None:
    assert compute_safety_stock(5.0, 2.0, 0.0, 0.0) == 0.0
    assert compute_safety_stock(5.0, 0.0, 10.0, 0.0) == 0.0

    with pytest.raises(ValueError):
        compute_safety_stock(-1.0, 2.0, 5.0)
    with pytest.raises(ValueError):
        compute_safety_stock(5.0, 2.0, 5.0, service_level=1.0)


def test_evaluate_sku_policy_triggers_reorder_hold_and_overstock() -> None:
    cfg = InventoryPolicyConfig(service_level=0.95, review_cycle_days=14)

    # High stockout risk -> REORDER
    low_stock = evaluate_sku_inventory_policy(
        product_id="sku_low",
        category="health_beauty",
        evaluation_date="2018-08-31",
        on_hand_qty=5,
        incoming_qty=0,
        reserved_qty=1,
        expected_daily_demand=2.0,
        demand_std_daily=0.8,
        avg_lead_time_days=10.0,
        lead_time_std_days=2.0,
        forecast_model_name="PatchTST",
        policy=cfg,
    )
    assert low_stock["risk_classification"]["stockout_risk"] == "HIGH"
    assert low_stock["recommended_action"] == "REORDER"
    assert low_stock["recommended_order_qty"] > 0
    assert low_stock["data_provenance"] == SYNTHETIC_SOURCE_LABEL
    assert "Reorder Point" in low_stock["explanation"]

    # High overstock risk -> REDUCE_ORDER
    over_stock = evaluate_sku_inventory_policy(
        product_id="sku_high",
        category="health_beauty",
        evaluation_date="2018-08-31",
        on_hand_qty=400,
        incoming_qty=0,
        reserved_qty=0,
        expected_daily_demand=2.0,
        demand_std_daily=0.5,
        avg_lead_time_days=10.0,
        lead_time_std_days=1.0,
        forecast_model_name="PatchTST",
        policy=cfg,
    )
    assert over_stock["risk_classification"]["stockout_risk"] == "LOW"
    assert over_stock["risk_classification"]["overstock_risk"] == "HIGH"
    assert over_stock["recommended_action"] == "REDUCE_ORDER"
    assert over_stock["recommended_order_qty"] == 0

    # Balanced stock -> HOLD
    healthy = evaluate_sku_inventory_policy(
        product_id="sku_ok",
        category="health_beauty",
        evaluation_date="2018-08-31",
        on_hand_qty=65,
        incoming_qty=10,
        reserved_qty=0,
        expected_daily_demand=2.0,
        demand_std_daily=0.5,
        avg_lead_time_days=10.0,
        lead_time_std_days=1.0,
        forecast_model_name="PatchTST",
        policy=cfg,
    )
    assert healthy["risk_classification"]["stockout_risk"] == "LOW"
    assert healthy["risk_classification"]["overstock_risk"] == "LOW"
    assert healthy["recommended_action"] == "HOLD"


def test_supplier_risk_classification_tiers() -> None:
    tier_high, _ = classify_supplier_risk(otd_rate_pct=75.0, avg_lead_time_days=18.0, std_lead_time_days=9.0)
    tier_low, _ = classify_supplier_risk(otd_rate_pct=97.0, avg_lead_time_days=8.0, std_lead_time_days=3.0)
    assert tier_high == "HIGH"
    assert tier_low == "LOW"


def test_postgres_supply_chain_and_inventory_integration() -> None:
    sc_summary = get_supply_chain_risk_summary(engine, min_delivered_orders=20)
    assert sc_summary["evaluated_suppliers"] > 100
    assert 0.0 < sc_summary["weighted_otd_rate_pct"] <= 100.0
    assert sc_summary["data_provenance"] == "observed_real"

    suppliers = get_supplier_performance(engine, min_delivered_orders=20, limit=10)
    assert len(suppliers) == 10
    assert (suppliers["data_provenance"] == "observed_real").all()

    counts = populate_synthetic_inventory_in_postgres(
        engine, top_n_products=100, window_days=30, random_state=42
    )
    assert counts["synthetic_inventory_snapshots"] == 3000

    intel = compute_inventory_intelligence(engine)
    assert intel["overview"]["tracked_skus"] == 100
    assert intel["overview"]["inventory_data_provenance"] == SYNTHETIC_SOURCE_LABEL
    assert len(intel["recommendations"]) == 100
    assert set(intel["sku_table"]["recommended_action"]).issubset(
        {"REORDER", "HOLD", "REDUCE_ORDER"}
    )
