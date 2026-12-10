"""Anomaly detection pipelines for demand shifts, order patterns, and inventory movements.

All flagged records are emitted as investigation triggers (`investigation_trigger`)
rather than confirmed fraud or operational failures, with explicit data provenance.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler
from sqlalchemy import text
from sqlalchemy.engine import Engine

from src.analytics.sales import DEFAULT_ACTIVE_END, DEFAULT_ACTIVE_START
from src.analytics.synthetic_inventory import SYNTHETIC_SOURCE_LABEL

ORDER_ISO_FEATURES: list[str] = [
    "order_revenue",
    "total_freight",
    "item_count",
    "freight_ratio",
    "delivery_lead_time_days",
]


def _is_retail_event_date(dt_series: pd.Series, is_holiday: pd.Series | None = None) -> pd.Series:
    """Identify known Brazilian holidays and Black Friday retail window dates."""
    dt = pd.to_datetime(dt_series)
    bf_window = (dt.dt.month == 11) & (dt.dt.day >= 20) & (dt.dt.day <= 30)
    if is_holiday is not None:
        return bf_window | is_holiday.fillna(False).astype(bool)
    return bf_window


def detect_demand_anomalies(
    panel_df: pd.DataFrame,
    z_threshold: float = 3.0,
    rolling_window: int = 28,
    min_periods: int = 14,
) -> pd.DataFrame:
    """Detect demand spikes and drops using causal robust rolling median/MAD Z-score and IQR."""
    if panel_df.empty:
        return pd.DataFrame()

    df = panel_df.sort_values(["series_id", "date"]).copy()
    df["date"] = pd.to_datetime(df["date"])

    frames: list[pd.DataFrame] = []
    for _, grp in df.groupby("series_id", sort=False):
        g = grp.sort_values("date").copy()
        shifted = g["demand"].shift(1)

        roll_median = shifted.rolling(window=rolling_window, min_periods=min_periods).median()
        roll_mad = shifted.rolling(window=rolling_window, min_periods=min_periods).apply(
            lambda x: float(np.median(np.abs(x - np.median(x)))),
            raw=True,
        )
        roll_q1 = shifted.rolling(window=rolling_window, min_periods=min_periods).quantile(0.25)
        roll_q3 = shifted.rolling(window=rolling_window, min_periods=min_periods).quantile(0.75)
        roll_iqr = roll_q3 - roll_q1

        robust_scale = np.maximum.reduce(
            [
                1.4826 * roll_mad.fillna(0.0).to_numpy(dtype=float),
                (roll_iqr.fillna(0.0) / 1.349).to_numpy(dtype=float),
                np.ones(len(g), dtype=float),
            ]
        )
        z_score = (g["demand"] - roll_median) / robust_scale

        iqr_upper = roll_q3 + 1.5 * np.maximum(roll_iqr, 1.0)
        iqr_lower = np.maximum(0.0, roll_q1 - 1.5 * np.maximum(roll_iqr, 1.0))

        g["expected_baseline"] = roll_median.round(2)
        g["rolling_scale"] = np.round(robust_scale, 2)
        g["z_score"] = z_score.round(2)
        g["iqr_lower"] = iqr_lower.round(2)
        g["iqr_upper"] = iqr_upper.round(2)

        valid_window = roll_median.notna()
        z_flag = valid_window & (z_score.abs() >= z_threshold)
        iqr_flag = valid_window & ((g["demand"] > iqr_upper) | (g["demand"] < iqr_lower))

        g["is_anomaly"] = z_flag & iqr_flag
        g["anomaly_type"] = np.where(
            ~g["is_anomaly"],
            "normal",
            np.where(g["z_score"] > 0, "demand_spike", "demand_drop"),
        )
        g["severity"] = np.where(
            ~g["is_anomaly"],
            "NONE",
            np.where(g["z_score"].abs() >= max(4.0, z_threshold + 1.0), "HIGH", "MEDIUM"),
        )
        frames.append(g)

    scored = pd.concat(frames, ignore_index=True)
    anomalies = scored.loc[scored["is_anomaly"]].copy()
    if anomalies.empty:
        return anomalies

    holiday_col = anomalies["is_holiday"] if "is_holiday" in anomalies.columns else None
    anomalies["known_calendar_event"] = _is_retail_event_date(anomalies["date"], holiday_col)
    anomalies["triage_context"] = np.where(
        anomalies["known_calendar_event"],
        "known_holiday_or_retail_event_likely_benign",
        "unexplained_shift_requires_investigation",
    )
    anomalies["status"] = "investigation_trigger"
    anomalies["data_provenance"] = "observed_real"
    anomalies["detection_method"] = (
        f"causal_robust_rolling_zscore_iqr(w={rolling_window},z={z_threshold})"
    )

    anomalies["explanation"] = [
        (
            f"{row.series_id} recorded {row.demand:.0f} units on {row.date.date()} vs. "
            f"trailing {rolling_window}d median {row.expected_baseline:.1f} "
            f"(robust Z={row.z_score:+.2f}, IQR=[{row.iqr_lower:.1f}, {row.iqr_upper:.1f}])."
        )
        for row in anomalies.itertuples(index=False)
    ]

    cols = [
        "date",
        "series_id",
        "series_type",
        "demand",
        "expected_baseline",
        "z_score",
        "anomaly_type",
        "severity",
        "known_calendar_event",
        "triage_context",
        "status",
        "detection_method",
        "data_provenance",
        "explanation",
    ]
    return (
        anomalies[cols]
        .sort_values(
            ["severity", "z_score"],
            key=lambda s: s.abs() if s.name == "z_score" else s,
            ascending=[True, False],
        )
        .reset_index(drop=True)
    )


def fetch_order_feature_frame(
    engine: Engine,
    start_date: date | None = DEFAULT_ACTIVE_START,
    end_date: date | None = DEFAULT_ACTIVE_END,
) -> pd.DataFrame:
    """Extract order-level financial, basket-size, and fulfillment features from PostgreSQL."""
    clauses = ["o.order_status NOT IN ('canceled', 'unavailable')"]
    params: dict[str, Any] = {}
    if start_date is not None:
        clauses.append("o.order_purchase_timestamp >= :start_ts")
        params["start_ts"] = datetime.combine(start_date, time.min)
    if end_date is not None:
        clauses.append("o.order_purchase_timestamp < :end_ts_excl")
        params["end_ts_excl"] = datetime.combine(end_date + timedelta(days=1), time.min)

    where_clause = " AND ".join(clauses)

    query = text(
        f"""
        SELECT
            o.order_id,
            o.order_purchase_timestamp::DATE AS order_date,
            o.order_status,
            c.state AS customer_state,
            COALESCE(SUM(oi.price), 0)::FLOAT AS order_revenue,
            COALESCE(SUM(oi.freight_value), 0)::FLOAT AS total_freight,
            COUNT(*)::INT AS item_count,
            COUNT(DISTINCT oi.product_id)::INT AS distinct_products,
            o.delivery_lead_time_days::FLOAT AS delivery_lead_time_days,
            o.delivery_delay_days::FLOAT AS delivery_delay_days,
            o.has_chronology_anomaly
        FROM orders o
        INNER JOIN order_items oi ON o.order_id = oi.order_id
        INNER JOIN customers c ON o.customer_id = c.customer_id
        WHERE {where_clause}
        GROUP BY
            o.order_id,
            o.order_purchase_timestamp::DATE,
            o.order_status,
            c.state,
            o.delivery_lead_time_days,
            o.delivery_delay_days,
            o.has_chronology_anomaly
        ORDER BY o.order_purchase_timestamp::DATE ASC, o.order_id ASC
        """
    )

    df = pd.read_sql_query(query, engine, params=params)
    if df.empty:
        return df

    df["freight_ratio"] = np.where(
        df["order_revenue"] > 0,
        (df["total_freight"] / df["order_revenue"]).round(4),
        0.0,
    )
    return df


def detect_order_anomalies_from_df(
    orders_df: pd.DataFrame,
    contamination: float = 0.01,
    random_state: int = 42,
) -> pd.DataFrame:
    """Detect abnormal order patterns using multivariate Isolation Forest."""
    if len(orders_df) < 20:
        raise ValueError("At least 20 orders are required for Isolation Forest anomaly detection.")
    if not (0.0 < contamination <= 0.2):
        raise ValueError("contamination must be in (0.0, 0.2].")

    df = orders_df.copy()
    median_lt = float(df["delivery_lead_time_days"].median())
    if np.isnan(median_lt):
        median_lt = 0.0
    df["delivery_lead_time_days"] = df["delivery_lead_time_days"].fillna(median_lt)

    X_raw = df[ORDER_ISO_FEATURES].astype(float).clip(lower=0.0)
    X_log = np.log1p(X_raw)
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X_log)

    iso = IsolationForest(
        n_estimators=200,
        contamination=contamination,
        random_state=random_state,
        n_jobs=-1,
    )
    preds = iso.fit_predict(X_scaled)
    anomaly_scores = -iso.decision_function(X_scaled)

    df["anomaly_score"] = np.round(anomaly_scores, 4)
    df["is_anomaly"] = preds == -1

    flagged = df.loc[df["is_anomaly"]].copy()
    if flagged.empty:
        return flagged

    flagged_indices = flagged.index.to_numpy()
    pos_map = {idx: pos for pos, idx in enumerate(df.index)}
    row_positions = [pos_map[i] for i in flagged_indices]
    z_matrix = X_scaled[row_positions]

    drivers: list[str] = []
    severities: list[str] = []
    explanations: list[str] = []

    score_p90 = float(np.quantile(flagged["anomaly_score"], 0.90))
    for i, row in enumerate(flagged.itertuples(index=False)):
        abs_z = np.abs(z_matrix[i])
        top_idx = int(np.argmax(abs_z))
        driver_feat = ORDER_ISO_FEATURES[top_idx]
        driver_z = float(z_matrix[i, top_idx])
        drivers.append(driver_feat)

        sev = "HIGH" if float(row.anomaly_score) >= score_p90 else "MEDIUM"
        severities.append(sev)
        explanations.append(
            f"Order {row.order_id} flagged by Isolation Forest (score={row.anomaly_score:.4f}); "
            f"primary driver: {driver_feat} (standardized z={driver_z:+.2f}, "
            f"revenue={row.order_revenue:.2f}, items={row.item_count}, "
            f"lead_time={row.delivery_lead_time_days:.1f}d)."
        )

    flagged["primary_driver"] = drivers
    flagged["severity"] = severities
    flagged["anomaly_type"] = "abnormal_order_pattern"
    flagged["status"] = "investigation_trigger"
    flagged["detection_method"] = f"isolation_forest(contamination={contamination})"
    flagged["data_provenance"] = "observed_real"
    flagged["explanation"] = explanations

    cols = [
        "order_id",
        "order_date",
        "customer_state",
        "order_revenue",
        "total_freight",
        "item_count",
        "freight_ratio",
        "delivery_lead_time_days",
        "has_chronology_anomaly",
        "anomaly_score",
        "primary_driver",
        "severity",
        "anomaly_type",
        "status",
        "detection_method",
        "data_provenance",
        "explanation",
    ]
    return flagged[cols].sort_values("anomaly_score", ascending=False).reset_index(drop=True)


def detect_order_anomalies(
    engine: Engine,
    start_date: date | None = DEFAULT_ACTIVE_START,
    end_date: date | None = DEFAULT_ACTIVE_END,
    contamination: float = 0.01,
    random_state: int = 42,
) -> tuple[pd.DataFrame, int]:
    """Load orders from PostgreSQL and return flagged order anomalies plus total order count."""
    orders_df = fetch_order_feature_frame(engine, start_date=start_date, end_date=end_date)
    if orders_df.empty:
        return pd.DataFrame(), 0
    flagged = detect_order_anomalies_from_df(
        orders_df, contamination=contamination, random_state=random_state
    )
    return flagged, int(len(orders_df))


def detect_inventory_movement_anomalies(
    engine: Engine,
    z_threshold: float = 2.8,
    min_abs_delta: int = 8,
) -> pd.DataFrame:
    """Detect abrupt daily stock movements in the isolated synthetic inventory layer."""
    query = text(
        """
        SELECT
            s.snapshot_date,
            s.product_id,
            pc.category_name_en AS category,
            s.on_hand_qty,
            s.incoming_qty,
            s.data_source_type
        FROM synthetic_inventory_snapshots s
        INNER JOIN products p ON s.product_id = p.product_id
        INNER JOIN product_categories pc ON p.category_name_pt = pc.category_name_pt
        ORDER BY s.product_id ASC, s.snapshot_date ASC
        """
    )
    snaps = pd.read_sql_query(query, engine)
    if snaps.empty:
        return pd.DataFrame()

    return detect_inventory_movement_anomalies_from_df(
        snaps, z_threshold=z_threshold, min_abs_delta=min_abs_delta
    )


def detect_inventory_movement_anomalies_from_df(
    snapshots_df: pd.DataFrame,
    z_threshold: float = 2.8,
    min_abs_delta: int = 8,
) -> pd.DataFrame:
    """Flag abrupt daily stock deltas per SKU using robust median/MAD z-scores."""
    if snapshots_df.empty:
        return pd.DataFrame()

    df = snapshots_df.sort_values(["product_id", "snapshot_date"]).copy()
    df["prev_on_hand"] = df.groupby("product_id")["on_hand_qty"].shift(1)
    df["stock_delta"] = df["on_hand_qty"] - df["prev_on_hand"]
    valid = df.dropna(subset=["stock_delta"]).copy()

    flagged_rows: list[pd.DataFrame] = []
    for _, grp in valid.groupby("product_id", sort=False):
        deltas = grp["stock_delta"].to_numpy(dtype=float)
        med = float(np.median(deltas))
        mad = float(np.median(np.abs(deltas - med)))
        scale = max(1.4826 * mad, float(np.std(deltas, ddof=0)), 1.0)
        rob_z = (deltas - med) / scale

        g = grp.copy()
        g["robust_z"] = np.round(rob_z, 2)
        mask = (np.abs(rob_z) >= z_threshold) & (np.abs(deltas) >= min_abs_delta)
        if mask.any():
            sub = g.loc[mask].copy()
            sub["anomaly_type"] = np.where(
                sub["stock_delta"] < 0,
                "abrupt_stock_depletion",
                "abrupt_stock_replenishment_jump",
            )
            sub["severity"] = np.where(sub["robust_z"].abs() >= 4.5, "HIGH", "MEDIUM")
            flagged_rows.append(sub)

    if not flagged_rows:
        return pd.DataFrame()

    res = pd.concat(flagged_rows, ignore_index=True)
    res["status"] = "investigation_trigger"
    res["detection_method"] = f"robust_mad_zscore(z={z_threshold},min_delta={min_abs_delta})"
    if "data_source_type" in res.columns:
        res["data_provenance"] = res["data_source_type"]
    else:
        res["data_provenance"] = SYNTHETIC_SOURCE_LABEL

    res["explanation"] = [
        (
            f"SKU {row.product_id} stock changed by {int(row.stock_delta):+d} units "
            f"(from {int(row.prev_on_hand)} to {int(row.on_hand_qty)}) on {row.snapshot_date} "
            f"(robust Z={row.robust_z:+.2f})."
        )
        for row in res.itertuples(index=False)
    ]

    cols = [
        "snapshot_date",
        "product_id",
        "category",
        "prev_on_hand",
        "on_hand_qty",
        "stock_delta",
        "robust_z",
        "anomaly_type",
        "severity",
        "status",
        "detection_method",
        "data_provenance",
        "explanation",
    ]
    return (
        res[cols]
        .sort_values("robust_z", key=lambda s: s.abs(), ascending=False)
        .reset_index(drop=True)
    )


def evaluate_false_positive_sensitivity(
    panel_df: pd.DataFrame,
    thresholds: tuple[float, ...] = (2.5, 3.0, 3.5, 4.0),
) -> pd.DataFrame:
    """Assess alert volume and known-event false-positive rates across Z-score thresholds."""
    total_obs = int(len(panel_df))
    rows: list[dict[str, Any]] = []

    for z_th in thresholds:
        flagged = detect_demand_anomalies(panel_df, z_threshold=z_th)
        n_flagged = int(len(flagged))
        flag_rate_pct = round((n_flagged / total_obs * 100.0), 3) if total_obs > 0 else 0.0
        n_known_event = int(flagged["known_calendar_event"].sum()) if n_flagged > 0 else 0
        known_event_share = round((n_known_event / n_flagged * 100.0), 2) if n_flagged > 0 else 0.0
        n_spikes = int((flagged["anomaly_type"] == "demand_spike").sum()) if n_flagged > 0 else 0
        n_drops = int((flagged["anomaly_type"] == "demand_drop").sum()) if n_flagged > 0 else 0

        rows.append(
            {
                "z_threshold": z_th,
                "total_alerts": n_flagged,
                "alert_rate_pct": flag_rate_pct,
                "spikes": n_spikes,
                "drops": n_drops,
                "known_event_alerts": n_known_event,
                "likely_benign_event_share_pct": known_event_share,
            }
        )

    return pd.DataFrame(rows)
