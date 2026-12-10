"""CI-safe tests for MLflow tracking, monitoring (quality/drift/degradation), and API contracts."""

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
    log_model_experiment_run,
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


def test_mlflow_tracking_logs_params_metrics_and_artifact(tmp_path: Path) -> None:
    tracking_uri = f"sqlite:///{(tmp_path / 'mlflow.db').as_posix()}"
    exp_id = configure_mlflow(tracking_uri=tracking_uri, experiment_name="test_forecasting")
    assert exp_id

    artifact_file = tmp_path / "sample_artifact.txt"
    artifact_file.write_text("model summary", encoding="utf-8")

    fp = compute_dataset_fingerprint(_make_panel(60))
    run_id = log_model_experiment_run(
        run_name="unit_test_run",
        model_family="xgboost",
        params={"max_depth": 5, "horizon": 28},
        metrics={"category_wape_pct": 39.5, "category_mae": 5.1},
        dataset_fingerprint=fp,
        artifact_paths=[artifact_file],
    )

    fetched = mlflow.get_run(run_id)
    assert fetched.data.params["max_depth"] == "5"
    assert fetched.data.metrics["category_wape_pct"] == 39.5
    assert fetched.data.tags["dataset_sha256"] == fp["sha256_prefix"]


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


def test_api_health_endpoint_with_mocked_dependencies() -> None:
    class _StubDBRepo:
        def check_connection(self) -> bool:
            return True

    class _StubArtifactRepo:
        def artifact_availability(self) -> dict[str, bool]:
            return {"patchtst_forecasts": True, "oof_backtest": True}

    app.dependency_overrides[get_db_repository] = lambda: _StubDBRepo()
    app.dependency_overrides[get_artifact_repository] = lambda: _StubArtifactRepo()
    try:
        client = TestClient(app)
        res = client.get("/health")
        assert res.status_code == 200
        body: dict[str, Any] = res.json()
        assert body["status"] == "ok"
        assert body["database"] == "ok"
    finally:
        app.dependency_overrides.clear()
