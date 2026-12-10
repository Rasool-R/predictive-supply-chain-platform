"""Unit and integration tests for statistical and Isolation Forest anomaly detection."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.db.session import engine
from src.ml.anomaly.detectors import (
    detect_demand_anomalies,
    detect_inventory_movement_anomalies,
    detect_inventory_movement_anomalies_from_df,
    detect_order_anomalies,
    detect_order_anomalies_from_df,
    evaluate_false_positive_sensitivity,
)


def _synthetic_demand_series_with_spike() -> pd.DataFrame:
    dates = pd.date_range("2017-10-01", periods=70, freq="D")
    rng = np.random.default_rng(7)
    demand = np.round(rng.normal(20.0, 2.0, size=70)).clip(min=5.0)
    # Inject a sharp spike on Black Friday (2017-11-24 = index 54) and an unexplained drop
    demand[54] = 85.0
    demand[62] = 0.0
    return pd.DataFrame(
        {
            "date": dates,
            "series_id": "health_beauty",
            "series_type": "category",
            "demand": demand,
            "is_holiday": dates == pd.Timestamp("2017-11-24"),
        }
    )


def test_demand_anomaly_detector_flags_spike_drop_and_known_event() -> None:
    panel = _synthetic_demand_series_with_spike()
    flagged = detect_demand_anomalies(panel, z_threshold=3.0, rolling_window=28)

    assert not flagged.empty
    assert (flagged["status"] == "investigation_trigger").all()
    assert (flagged["data_provenance"] == "observed_real").all()

    bf_row = flagged.loc[flagged["date"] == pd.Timestamp("2017-11-24")]
    assert len(bf_row) == 1
    assert bf_row.iloc[0]["anomaly_type"] == "demand_spike"
    assert bool(bf_row.iloc[0]["known_calendar_event"]) is True
    assert bf_row.iloc[0]["triage_context"] == "known_holiday_or_retail_event_likely_benign"

    drop_row = flagged.loc[flagged["date"] == pd.Timestamp("2017-12-02")]
    assert len(drop_row) == 1
    assert drop_row.iloc[0]["anomaly_type"] == "demand_drop"
    assert bool(drop_row.iloc[0]["known_calendar_event"]) is False


def test_false_positive_sensitivity_monotonic_with_threshold() -> None:
    panel = _synthetic_demand_series_with_spike()
    sens = evaluate_false_positive_sensitivity(panel, thresholds=(2.5, 3.0, 4.0))
    assert len(sens) == 3
    assert sens["total_alerts"].is_monotonic_decreasing


def test_isolation_forest_flags_extreme_synthetic_order() -> None:
    rng = np.random.default_rng(42)
    n = 150
    orders = pd.DataFrame(
        {
            "order_id": [f"ord_{i}" for i in range(n)],
            "order_date": pd.date_range("2018-01-01", periods=n, freq="D").date,
            "customer_state": ["SP"] * n,
            "order_revenue": rng.uniform(50.0, 200.0, size=n).round(2),
            "total_freight": rng.uniform(10.0, 30.0, size=n).round(2),
            "item_count": rng.integers(1, 3, size=n),
            "freight_ratio": rng.uniform(0.08, 0.25, size=n).round(4),
            "delivery_lead_time_days": rng.uniform(6.0, 15.0, size=n).round(2),
            "has_chronology_anomaly": [False] * n,
        }
    )
    # Inject clear multivariate outlier
    orders.loc[0, "order_revenue"] = 18500.0
    orders.loc[0, "item_count"] = 25
    orders.loc[0, "delivery_lead_time_days"] = 110.0

    flagged = detect_order_anomalies_from_df(orders, contamination=0.02, random_state=42)
    assert "ord_0" in set(flagged["order_id"])
    assert (flagged["status"] == "investigation_trigger").all()

    with pytest.raises(ValueError):
        detect_order_anomalies_from_df(orders.head(10))


def test_inventory_movement_anomaly_detector_flags_abrupt_drop() -> None:
    dates = pd.date_range("2018-08-01", periods=20, freq="D").date
    qty = [100 - i for i in range(20)]
    qty[12] = 40  # Abrupt -49 unit depletion
    for i in range(13, 20):
        qty[i] = max(0, qty[i - 1] - 1)

    snaps = pd.DataFrame(
        {
            "snapshot_date": dates,
            "product_id": ["sku_1"] * 20,
            "category": ["health_beauty"] * 20,
            "on_hand_qty": qty,
            "incoming_qty": [0] * 20,
            "data_source_type": ["synthetic_simulation"] * 20,
        }
    )
    flagged = detect_inventory_movement_anomalies_from_df(snaps, z_threshold=2.8, min_abs_delta=8)
    assert not flagged.empty
    assert (flagged["data_provenance"] == "synthetic_simulation").all()
    assert "abrupt_stock_depletion" in set(flagged["anomaly_type"])


def test_postgres_anomaly_detection_integration() -> None:
    order_anoms, total_orders = detect_order_anomalies(engine, contamination=0.01, random_state=42)
    assert total_orders > 90000
    assert 0.005 <= (len(order_anoms) / total_orders) <= 0.015
    assert (order_anoms["status"] == "investigation_trigger").all()

    inv_anoms = detect_inventory_movement_anomalies(engine, z_threshold=2.8, min_abs_delta=8)
    if not inv_anoms.empty:
        assert (inv_anoms["data_provenance"] == "synthetic_simulation").all()
