"""CI-safe API contract, OpenAPI coverage, validation, and degraded-mode tests."""

from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient

from src.api.dependencies import get_artifact_repository, get_db_repository
from src.api.main import app


class _HealthyDBRepo:
    def check_connection(self) -> bool:
        return True


class _UnavailableDBRepo:
    def check_connection(self) -> bool:
        return False


class _StubArtifactRepo:
    def artifact_availability(self) -> dict[str, bool]:
        return {
            "patchtst_forecasts": True,
            "xgboost_forecasts": True,
            "oof_backtest": True,
            "inventory_recommendations": True,
            "anomalies_summary": True,
            "monitoring_report": True,
        }

    def load_monitoring_report(self) -> dict[str, Any]:
        return {
            "generated_at_utc": "2026-12-13T18:00:00+00:00",
            "overall_status": "WARN",
            "dataset_fingerprint": {"rows": 7904, "sha256_prefix": "7645784af9c2ea32"},
            "data_quality": {"status": "PASS", "total_rows": 7904, "duplicate_keys": 0},
            "data_drift": {
                "status": "WARN",
                "high_drift_series_count": 2,
                "moderate_drift_series_count": 0,
                "series_drift": [
                    {
                        "series_id": "health_beauty",
                        "reference_mean": 18.5,
                        "recent_mean": 25.1,
                        "mean_shift_pct": 35.68,
                        "psi": 0.312,
                        "drift_level": "HIGH",
                    },
                    {
                        "series_id": "watches_gifts",
                        "reference_mean": 14.0,
                        "recent_mean": 21.0,
                        "mean_shift_pct": 50.0,
                        "psi": 0.285,
                        "drift_level": "HIGH",
                    },
                    {
                        "series_id": "bed_bath_table",
                        "reference_mean": 22.0,
                        "recent_mean": 22.5,
                        "mean_shift_pct": 2.27,
                        "psi": 0.041,
                        "drift_level": "LOW",
                    },
                ],
            },
            "forecast_degradation": {"status": "PASS", "wape_degradation_threshold_pct": 5.0},
            "latency_benchmarks": {"parquet_forecast_read": {"mean_ms": 4.2, "p95_ms": 5.1}},
            "mlflow_runs": {"PatchTST": "d63d8ddf"},
            "model_registry": {
                "registered_model_name": "supply_chain_demand_forecaster",
                "version": "1",
                "alias": "champion",
                "model_uri": "models:/supply_chain_demand_forecaster@champion",
                "source_run_id": "d63d8ddf",
                "model_name": "PatchTST",
                "model_family": "attention_transformer_keras",
                "category_wape_pct": 38.16,
                "dataset_sha256": "7645784af9c2ea32",
            },
        }


def test_openapi_schema_exposes_all_core_domains() -> None:
    client = TestClient(app)
    res = client.get("/openapi.json")
    assert res.status_code == 200
    paths = set(res.json().get("paths", {}).keys())

    required_paths = {
        "/health",
        "/api/v1/overview",
        "/api/v1/sales/overview",
        "/api/v1/sales/trends",
        "/api/v1/sales/categories",
        "/api/v1/sales/products",
        "/api/v1/customers/metrics",
        "/api/v1/customers/segments",
        "/api/v1/customers/cohorts",
        "/api/v1/customers/retention",
        "/api/v1/forecasts/models",
        "/api/v1/forecasts/evaluation",
        "/api/v1/inventory/overview",
        "/api/v1/inventory/risks",
        "/api/v1/suppliers/performance",
        "/api/v1/supply-chain/risks",
        "/api/v1/anomalies/summary",
        "/api/v1/anomalies",
        "/api/v1/monitoring/status",
        "/api/v1/monitoring/drift",
    }
    missing = required_paths - paths
    assert not missing, f"Missing expected API routes in OpenAPI schema: {missing}"


def test_health_degraded_status_and_latency_header() -> None:
    app.dependency_overrides[get_db_repository] = lambda: _UnavailableDBRepo()
    app.dependency_overrides[get_artifact_repository] = lambda: _StubArtifactRepo()
    try:
        client = TestClient(app)
        res = client.get("/health")
        assert res.status_code == 200
        body = res.json()
        assert body["status"] == "degraded"
        assert body["database"] == "unavailable"
        header_names = {k.lower() for k in res.headers.keys()}
        assert "x-process-time-ms" in header_names
    finally:
        app.dependency_overrides.clear()


def test_query_parameter_validation_rejects_invalid_inputs() -> None:
    app.dependency_overrides[get_db_repository] = lambda: _HealthyDBRepo()
    app.dependency_overrides[get_artifact_repository] = lambda: _StubArtifactRepo()
    try:
        client = TestClient(app)
        assert client.get("/api/v1/monitoring/drift", params={"limit": 500}).status_code == 422
        assert client.get("/api/v1/monitoring/drift", params={"offset": -1}).status_code == 422
        assert client.get("/api/v1/sales/trends", params={"granularity": "yearly"}).status_code == 422
        assert client.get("/api/v1/sales/overview", params={"start_date": "invalid"}).status_code == 422
    finally:
        app.dependency_overrides.clear()


def test_monitoring_drift_filtering_and_pagination() -> None:
    app.dependency_overrides[get_artifact_repository] = lambda: _StubArtifactRepo()
    try:
        client = TestClient(app)
        res = client.get(
            "/api/v1/monitoring/drift",
            params={"drift_level": "HIGH", "limit": 1, "offset": 0},
        )
        assert res.status_code == 200
        payload = res.json()
        assert payload["analytical_layer"] == "predicted"
        assert payload["pagination"]["total"] == 2
        assert payload["pagination"]["has_more"] is True
        assert len(payload["items"]) == 1
        assert payload["items"][0]["drift_level"] == "HIGH"
    finally:
        app.dependency_overrides.clear()
