"""CI-safe tests for MLflow tracking, Model Registry, monitoring, and API contracts."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import mlflow
import numpy as np
import pandas as pd
from fastapi.testclient import TestClient

from src.api.dependencies import get_artifact_repository, get_db_repository
from src.api.main import app
from src.ml.mlops.monitoring import (
    benchmark_latency_ms,
    build_monitoring_report,
    check_demand_data_drift,
    check_forecast_error_degradation,
    check_input_data_quality,
    compute_psi,
)
from src.ml.mlops.tracking import (
    compute_dataset_fingerprint,
    configure_mlflow,
    get_registered_model_summary,
    log_model_experiment_run,
    register_champion_model,
)


def _make_panel(n_days: int = 260, shift_recent: bool = False) -> pd.DataFrame:
    rng = np.random.default_rng(7)
    dates = pd.date_range("2018-01-01", periods=n_days, freq="D")
    rows = []
    for sid, stype, base in [("health_beauty", "category", 20.0)]:
        demand = np.clip(rng.normal(base, 3.0, size=n_days), 1.0, None).round(0)
        if shift_recent:
            demand[-60:] = demand[-60:] * 3.0
        for dt, val in zip(dates, demand):
            rows.append(
                {
                    "date": dt,
                    "series_id": sid,
                    "series_type": stype,
                    "demand": float(val),
                    "net_revenue": float(val * 100.0),
                }
            )
    return pd.DataFrame(rows)


def test_dataset_fingerprint_is_deterministic() -> None:
    panel = _make_panel(100)
    fp1 = compute_dataset_fingerprint(panel)
    fp2 = compute_dataset_fingerprint(panel.copy())
    assert fp1["sha256_prefix"] == fp2["sha256_prefix"]
    assert fp1["rows"] == 100


def test_mlflow_tracking_and_model_registry_champion(tmp_path: Path) -> None:
    tracking_uri = f"sqlite:///{(tmp_path / 'mlflow.db').as_posix()}"
    exp_id = configure_mlflow(tracking_uri=tracking_uri, experiment_name="test_forecasting")
    assert exp_id

    artifact_dir = tmp_path / "patchtst"
    artifact_dir.mkdir(parents=True, exist_ok=True)
    (artifact_dir / "metadata.json").write_text('{"model": "PatchTST"}', encoding="utf-8")

    fp = compute_dataset_fingerprint(_make_panel(60))
    run_id = log_model_experiment_run(
        run_name="unit_test_patchtst",
        model_family="attention_transformer_keras",
        params={"patch_len": 8, "horizon": 28},
        metrics={"category_wape_pct": 38.16, "category_mae": 5.3},
        dataset_fingerprint=fp,
        artifact_paths=[artifact_dir],
    )

    fetched = mlflow.get_run(run_id)
    assert fetched.data.params["patch_len"] == "8"
    assert fetched.data.metrics["category_wape_pct"] == 38.16

    reg_name = "test_supply_chain_forecaster"
    reg_info = register_champion_model(
        run_id=run_id,
        artifact_subpath="patchtst",
        registered_model_name=reg_name,
        model_name="PatchTST",
        model_family="attention_transformer_keras",
        category_wape_pct=38.16,
        dataset_fingerprint=fp,
        alias="champion",
    )
    assert reg_info["version"] == "1"
    assert reg_info["alias"] == "champion"

    summary = get_registered_model_summary(reg_name, alias="champion")
    assert summary is not None
    assert summary["source_run_id"] == run_id
    assert summary["tags"]["model_name"] == "PatchTST"


def test_monitoring_quality_drift_degradation_and_latency() -> None:
    clean_panel = _make_panel(260, shift_recent=False)
    dq = check_input_data_quality(clean_panel)
    assert dq["status"] == "PASS"
    assert dq["duplicate_keys"] == 0
    assert dq["negative_demand_rows"] == 0

    shifted_panel = _make_panel(260, shift_recent=True)
    drift = check_demand_data_drift(shifted_panel, recent_window_days=60, reference_window_days=180)
    assert drift["high_drift_series_count"] == 1
    assert drift["status"] == "WARN"

    psi_identical = compute_psi(np.arange(100, dtype=float), np.arange(100, dtype=float))
    assert psi_identical < 0.01

    oof = pd.DataFrame(
        {
            "series_id": ["health_beauty"] * 8,
            "series_type": ["category"] * 8,
            "model_name": ["PatchTST"] * 8,
            "fold": [1, 1, 1, 1, 2, 2, 2, 2],
            "cutoff_date": ["2018-06-01"] * 4 + ["2018-07-01"] * 4,
            "y_true": [20.0, 20.0, 20.0, 20.0, 20.0, 20.0, 20.0, 20.0],
            "y_pred": [19.0, 21.0, 20.0, 20.0, 12.0, 12.0, 12.0, 12.0],
        }
    )
    deg = check_forecast_error_degradation(oof, wape_degradation_threshold_pct=5.0)
    assert deg["status"] == "WARN"
    assert deg["models"][0]["degradation_alert"] is True

    lat = benchmark_latency_ms(lambda: sum(range(1000)), n_runs=3)
    assert lat["runs"] == 3
    assert lat["mean_ms"] >= 0.0

    report = build_monitoring_report(clean_panel, oof, latency_benchmarks={"sample": lat})
    assert report["overall_status"] == "WARN"


def test_api_health_and_monitoring_endpoints_with_mocked_dependencies() -> None:
    class _StubDBRepo:
        def check_connection(self) -> bool:
            return True

    class _StubArtifactRepo:
        def artifact_availability(self) -> dict[str, bool]:
            return {
                "patchtst_forecasts": True,
                "oof_backtest": True,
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
                    "moderate_drift_series_count": 3,
                    "series_drift": [
                        {
                            "series_id": "health_beauty",
                            "reference_mean": 18.5,
                            "recent_mean": 25.1,
                            "mean_shift_pct": 35.68,
                            "psi": 0.312,
                            "drift_level": "HIGH",
                        }
                    ],
                },
                "forecast_degradation": {"status": "PASS", "wape_degradation_threshold_pct": 5.0},
                "latency_benchmarks": {"parquet_forecast_read": {"mean_ms": 4.2, "p95_ms": 5.1}},
                "mlflow_runs": {"PatchTST": "093bbafe"},
                "model_registry": {
                    "registered_model_name": "supply_chain_demand_forecaster",
                    "version": "1",
                    "alias": "champion",
                    "model_uri": "models:/supply_chain_demand_forecaster@champion",
                    "source_run_id": "093bbafe",
                    "model_name": "PatchTST",
                    "model_family": "attention_transformer_keras",
                    "category_wape_pct": 38.16,
                    "dataset_sha256": "7645784af9c2ea32",
                },
            }

    app.dependency_overrides[get_db_repository] = lambda: _StubDBRepo()
    app.dependency_overrides[get_artifact_repository] = lambda: _StubArtifactRepo()
    try:
        client = TestClient(app)
        res = client.get("/health")
        assert res.status_code == 200
        body: dict[str, Any] = res.json()
        assert body["status"] == "ok"
        assert body["database"] == "ok"

        mon = client.get("/api/v1/monitoring/status")
        assert mon.status_code == 200
        mon_body = mon.json()
        assert mon_body["overall_status"] == "WARN"
        assert mon_body["model_registry"]["alias"] == "champion"

        drift = client.get("/api/v1/monitoring/drift", params={"drift_level": "HIGH"})
        assert drift.status_code == 200
        assert len(drift.json()["items"]) == 1
    finally:
        app.dependency_overrides.clear()
