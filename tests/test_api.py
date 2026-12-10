"""Automated API contract, validation, error-handling, and integration tests."""

from __future__ import annotations

from fastapi.testclient import TestClient

from src.api.main import app

client = TestClient(app)


def test_health_and_executive_overview() -> None:
    res = client.get("/health")
    assert res.status_code == 200
    body = res.json()
    assert body["database"] == "ok"
    assert body["status"] == "ok"
    assert "X-Process-Time-Ms" in res.headers

    ov = client.get("/api/v1/overview")
    assert ov.status_code == 200
    ov_body = ov.json()
    assert set(ov_body.keys()) == {"sales", "customers", "supply_chain", "inventory", "anomalies"}
    assert ov_body["sales"]["order_count"] > 90000
    assert ov_body["customers"]["is_predictive_clv_supported"] is False


def test_sales_endpoints_and_query_validation() -> None:
    ov = client.get("/api/v1/sales/overview")
    assert ov.status_code == 200
    assert ov.json()["analytical_layer"] == "observed"
    assert ov.json()["net_revenue"] > 0

    trends = client.get("/api/v1/sales/trends", params={"granularity": "month"})
    assert trends.status_code == 200
    assert len(trends.json()["points"]) == 20

    season = client.get("/api/v1/sales/seasonality")
    assert season.status_code == 200
    assert len(season.json()["day_of_week"]) == 7

    cats = client.get("/api/v1/sales/categories", params={"limit": 5, "offset": 0})
    assert cats.status_code == 200
    assert len(cats.json()["items"]) == 5
    assert cats.json()["pagination"]["has_more"] is True

    prods = client.get(
        "/api/v1/sales/products",
        params={"category": "health_beauty", "limit": 5},
    )
    assert prods.status_code == 200
    assert len(prods.json()["items"]) == 5

    regions = client.get("/api/v1/sales/regions", params={"limit": 10})
    assert regions.status_code == 200
    assert regions.json()["items"][0]["state"] == "SP"

    # Invalid date range -> 400 DomainAPIError
    bad_dates = client.get(
        "/api/v1/sales/overview",
        params={"start_date": "2018-08-01", "end_date": "2017-01-01"},
    )
    assert bad_dates.status_code == 400
    assert bad_dates.json()["error_code"] == "invalid_query"

    # Invalid granularity -> 422 Pydantic validation error
    bad_gran = client.get("/api/v1/sales/trends", params={"granularity": "yearly"})
    assert bad_gran.status_code == 422
    assert bad_gran.json()["error_code"] == "validation_error"


def test_customer_endpoints() -> None:
    metrics = client.get("/api/v1/customers/metrics")
    assert metrics.status_code == 200
    assert metrics.json()["is_predictive_clv_supported"] is False

    segs = client.get("/api/v1/customers/segments", params={"include_clustering": "false"})
    assert segs.status_code == 200
    assert len(segs.json()["rfm_segments"]) >= 5
    assert segs.json()["cluster_profiles"] is None

    cohorts = client.get("/api/v1/customers/cohorts", params={"max_periods": 6})
    assert cohorts.status_code == 200
    assert len(cohorts.json()["records"]) > 0

    ret = client.get("/api/v1/customers/retention", params={"limit": 5})
    assert ret.status_code == 200
    assert len(ret.json()["at_risk_customers"]) <= 5


def test_forecasting_endpoints_and_not_found() -> None:
    models = client.get("/api/v1/forecasts/models")
    assert models.status_code == 200
    model_names = {m["model_name"] for m in models.json()["models"]}
    assert {"PatchTST", "XGBoost", "ExponentialSmoothing_7d"}.issubset(model_names)

    ev = client.get("/api/v1/forecasts/evaluation")
    assert ev.status_code == 200
    assert len(ev.json()["category_benchmark"]) >= 6
    assert len(ev.json()["marketplace_benchmark"]) >= 6

    fc_list = client.get(
        "/api/v1/forecasts",
        params={"model_name": "PatchTST", "series_id": "health_beauty", "horizon_days": 14},
    )
    assert fc_list.status_code == 200
    assert len(fc_list.json()["items"]) == 14

    cat_fc = client.get(
        "/api/v1/forecasts/health_beauty",
        params={"model_name": "PatchTST", "horizon_days": 14, "lookback_days": 30},
    )
    assert cat_fc.status_code == 200
    cat_body = cat_fc.json()
    assert cat_body["target_type"] == "category"
    assert len(cat_body["forecast"]) == 14
    assert len(cat_body["historical"]) == 30

    missing = client.get("/api/v1/forecasts/nonexistent_sku_xyz_999")
    assert missing.status_code == 404
    assert missing.json()["error_code"] == "resource_not_found"


def test_inventory_and_supply_chain_endpoints() -> None:
    inv_ov = client.get("/api/v1/inventory/overview")
    assert inv_ov.status_code == 200
    assert inv_ov.json()["overview"]["inventory_data_provenance"] == "synthetic_simulation"

    risks = client.get("/api/v1/inventory/risks", params={"stockout_risk": "HIGH", "limit": 5})
    assert risks.status_code == 200
    assert risks.json()["data_provenance"] == "synthetic_simulation"

    recs = client.get("/api/v1/inventory/recommendations", params={"action": "REORDER", "limit": 5})
    assert recs.status_code == 200
    rec_items = recs.json()["items"]
    assert len(rec_items) > 0
    sample_sku = rec_items[0]["product_id"]

    sku_detail = client.get(f"/api/v1/inventory/{sample_sku}")
    assert sku_detail.status_code == 200
    assert sku_detail.json()["item"]["product_id"] == sample_sku
    assert sku_detail.json()["item"]["data_provenance"] == "synthetic_simulation"

    sku_404 = client.get("/api/v1/inventory/invalid_sku_999")
    assert sku_404.status_code == 404

    suppliers = client.get("/api/v1/suppliers/performance", params={"limit": 10})
    assert suppliers.status_code == 200
    assert suppliers.json()["data_provenance"] == "observed_real"
    assert len(suppliers.json()["items"]) == 10

    sc_risks = client.get("/api/v1/supply-chain/risks", params={"limit": 5})
    assert sc_risks.status_code == 200
    assert sc_risks.json()["data_provenance"] == "observed_real"
    assert sc_risks.json()["summary"]["evaluated_suppliers"] > 100


def test_anomaly_endpoints() -> None:
    summary = client.get("/api/v1/anomalies/summary")
    assert summary.status_code == 200
    assert "demand_anomalies" in summary.json()["summary"]

    demand = client.get("/api/v1/anomalies", params={"domain": "demand", "limit": 10})
    assert demand.status_code == 200
    assert demand.json()["data_provenance"] == "observed_real"
    for item in demand.json()["items"]:
        assert item["status"] == "investigation_trigger"

    inv_anoms = client.get("/api/v1/anomalies", params={"domain": "inventory", "limit": 10})
    assert inv_anoms.status_code == 200
    assert inv_anoms.json()["data_provenance"] == "synthetic_simulation"

    bad_domain = client.get("/api/v1/anomalies", params={"domain": "unknown_domain"})
    assert bad_domain.status_code == 400
