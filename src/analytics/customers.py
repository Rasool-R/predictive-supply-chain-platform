"""Customer behavior analytics: RFM segmentation, clustering, cohorts, and CLV feasibility."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from typing import Any

import numpy as np
import pandas as pd
from sklearn.cluster import DBSCAN, AgglomerativeClustering, KMeans
from sklearn.metrics import adjusted_rand_score, davies_bouldin_score, silhouette_score
from sklearn.preprocessing import StandardScaler
from sqlalchemy import text
from sqlalchemy.engine import Engine

from src.analytics.sales import DEFAULT_ACTIVE_END, DEFAULT_ACTIVE_START

CLUSTER_FEATURES: list[str] = [
    "recency_days",
    "frequency",
    "monetary",
    "avg_order_value",
    "distinct_categories",
]


def _quintile_score(series: pd.Series, reverse: bool = False) -> pd.Series:
    """Assign 1..5 quantile scores deterministically even with tied values."""
    ranked = series.rank(method="first", ascending=True)
    bins = pd.qcut(ranked, q=5, labels=[1, 2, 3, 4, 5]).astype(int)
    return (6 - bins) if reverse else bins


def _frequency_score(freq: pd.Series) -> pd.Series:
    """Assign domain-calibrated frequency scores (1..5) for skewed retail purchase counts."""
    return np.select(
        [freq >= 4, freq == 3, freq == 2],
        [5, 4, 3],
        default=1,
    ).astype(int)


def assign_rfm_segment(row: pd.Series) -> str:
    """Map RFM scores and repeat status to an interpretable commercial segment."""
    freq = int(row["frequency"])
    r = int(row["r_score"])
    m = int(row["m_score"])

    if freq >= 2:
        if r >= 4 and m >= 4:
            return "Champions (Repeat High-Value)"
        if r >= 3:
            return "Loyal Repeat Buyers"
        return "At-Risk Repeat Buyers"

    if r >= 4 and m >= 4:
        return "Recent High-Value One-Time"
    if r >= 4:
        return "Recent Standard One-Time"
    if r == 3:
        return "Mid-Recency One-Time"
    return "Dormant One-Time"


def compute_customer_rfm(
    engine: Engine,
    start_date: date | None = DEFAULT_ACTIVE_START,
    end_date: date | None = DEFAULT_ACTIVE_END,
    reference_date: date | None = None,
) -> pd.DataFrame:
    """Compute observed Recency, Frequency, Monetary metrics per persistent customer."""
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
        WITH order_summary AS (
            SELECT
                c.customer_unique_id,
                o.order_id,
                o.order_purchase_timestamp,
                SUM(oi.price)::FLOAT AS order_revenue,
                COUNT(*)::INT AS order_units,
                COUNT(DISTINCT p.category_name_pt)::INT AS order_categories
            FROM orders o
            INNER JOIN customers c ON o.customer_id = c.customer_id
            INNER JOIN order_items oi ON o.order_id = oi.order_id
            INNER JOIN products p ON oi.product_id = p.product_id
            WHERE {where_clause}
            GROUP BY c.customer_unique_id, o.order_id, o.order_purchase_timestamp
        ),
        customer_agg AS (
            SELECT
                customer_unique_id,
                MIN(order_purchase_timestamp) AS first_purchase_ts,
                MAX(order_purchase_timestamp) AS last_purchase_ts,
                COUNT(DISTINCT order_id)::INT AS frequency,
                SUM(order_revenue)::FLOAT AS monetary,
                SUM(order_units)::INT AS total_units,
                SUM(order_categories)::INT AS category_touches
            FROM order_summary
            GROUP BY customer_unique_id
        ),
        customer_state AS (
            SELECT DISTINCT ON (c.customer_unique_id)
                c.customer_unique_id,
                c.state
            FROM customers c
            INNER JOIN orders o ON c.customer_id = o.customer_id
            WHERE {where_clause}
            ORDER BY c.customer_unique_id, o.order_purchase_timestamp DESC
        )
        SELECT
            ca.customer_unique_id,
            cs.state,
            ca.first_purchase_ts,
            ca.last_purchase_ts,
            ca.frequency,
            ca.monetary,
            ca.total_units,
            GREATEST(1, LEAST(ca.category_touches, ca.total_units))::INT AS distinct_categories
        FROM customer_agg ca
        INNER JOIN customer_state cs ON ca.customer_unique_id = cs.customer_unique_id
        ORDER BY ca.monetary DESC
        """
    )

    df = pd.read_sql_query(query, engine, params=params)
    if df.empty:
        return df

    ref_date = reference_date or end_date or pd.to_datetime(df["last_purchase_ts"]).max().date()
    ref_ts = pd.Timestamp(datetime.combine(ref_date, time.max))

    last_ts = pd.to_datetime(df["last_purchase_ts"])
    first_ts = pd.to_datetime(df["first_purchase_ts"])

    df["recency_days"] = ((ref_ts - last_ts).dt.total_seconds() / 86400.0).clip(lower=0).round(1)
    df["tenure_days"] = ((last_ts - first_ts).dt.total_seconds() / 86400.0).clip(lower=0).round(1)
    df["monetary"] = df["monetary"].round(2)
    df["avg_order_value"] = (df["monetary"] / df["frequency"]).round(2)

    df["r_score"] = _quintile_score(df["recency_days"], reverse=True)
    df["f_score"] = _frequency_score(df["frequency"])
    df["m_score"] = _quintile_score(df["monetary"], reverse=False)
    df["rfm_score"] = (
        df["r_score"].astype(str) + df["f_score"].astype(str) + df["m_score"].astype(str)
    )
    df["rfm_segment"] = df.apply(assign_rfm_segment, axis=1)
    return df


def summarize_rfm_segments(rfm_df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate observed size, revenue share, and behavioral averages per RFM segment."""
    if rfm_df.empty:
        return pd.DataFrame()

    total_customers = len(rfm_df)
    total_revenue = float(rfm_df["monetary"].sum())

    summary = (
        rfm_df.groupby("rfm_segment", as_index=False)
        .agg(
            customer_count=("customer_unique_id", "count"),
            total_revenue=("monetary", "sum"),
            avg_recency_days=("recency_days", "mean"),
            avg_frequency=("frequency", "mean"),
            avg_monetary=("monetary", "mean"),
            avg_order_value=("avg_order_value", "mean"),
        )
        .sort_values("total_revenue", ascending=False)
        .reset_index(drop=True)
    )

    summary["customer_share_pct"] = (summary["customer_count"] / total_customers * 100.0).round(2)
    summary["revenue_share_pct"] = (
        (summary["total_revenue"] / total_revenue * 100.0).round(2) if total_revenue > 0 else 0.0
    )
    for col in (
        "total_revenue",
        "avg_recency_days",
        "avg_frequency",
        "avg_monetary",
        "avg_order_value",
    ):
        summary[col] = summary[col].round(2)

    return summary[
        [
            "rfm_segment",
            "customer_count",
            "customer_share_pct",
            "total_revenue",
            "revenue_share_pct",
            "avg_recency_days",
            "avg_frequency",
            "avg_monetary",
            "avg_order_value",
        ]
    ]


def _prepare_cluster_matrix(rfm_df: pd.DataFrame) -> tuple[np.ndarray, StandardScaler]:
    """Log-transform right-skewed RFM features and standardize to zero mean and unit variance."""
    raw = rfm_df[CLUSTER_FEATURES].astype(float).copy()
    logged = np.log1p(raw.clip(lower=0.0))
    scaler = StandardScaler()
    scaled = scaler.fit_transform(logged)
    return scaled, scaler


def run_customer_clustering(
    rfm_df: pd.DataFrame,
    k_candidates: tuple[int, ...] = (3, 4, 5),
    eval_sample_size: int = 8000,
    random_state: int = 42,
) -> dict[str, Any]:
    """Compare K-Means, Hierarchical Clustering, and DBSCAN with internal validity metrics."""
    if len(rfm_df) < 10:
        raise ValueError("At least 10 customer records are required for clustering.")

    X_scaled, _ = _prepare_cluster_matrix(rfm_df)
    rng = np.random.default_rng(random_state)

    n_total = len(rfm_df)
    sample_n = min(eval_sample_size, n_total)
    sample_idx = (
        rng.choice(n_total, size=sample_n, replace=False)
        if sample_n < n_total
        else np.arange(n_total)
    )
    X_sample = X_scaled[sample_idx]

    benchmarks: list[dict[str, Any]] = []
    best_k = k_candidates[0]
    best_score = -1.0

    for k in k_candidates:
        if k >= sample_n:
            continue

        km = KMeans(n_clusters=k, n_init=10, random_state=random_state)
        km_labels_sample = km.fit_predict(X_sample)
        km_sil = float(silhouette_score(X_sample, km_labels_sample))
        km_db = float(davies_bouldin_score(X_sample, km_labels_sample))

        ari_scores: list[float] = []
        sub_n = max(k + 5, int(sample_n * 0.75))
        for seed_offset in range(1, 4):
            sub_idx = rng.choice(sample_n, size=sub_n, replace=False)
            km_sub = KMeans(n_clusters=k, n_init=5, random_state=random_state + seed_offset)
            sub_preds = km_sub.fit_predict(X_sample[sub_idx])
            ari_scores.append(float(adjusted_rand_score(km_labels_sample[sub_idx], sub_preds)))
        km_stability = float(np.mean(ari_scores))

        benchmarks.append(
            {
                "algorithm": "K-Means",
                "params": f"k={k}",
                "n_clusters": k,
                "noise_pct": 0.0,
                "silhouette_score": round(km_sil, 4),
                "davies_bouldin_index": round(km_db, 4),
                "stability_ari": round(km_stability, 4),
            }
        )

        if km_sil > best_score:
            best_score = km_sil
            best_k = k

        agg = AgglomerativeClustering(n_clusters=k, linkage="ward")
        agg_labels = agg.fit_predict(X_sample)
        agg_sil = float(silhouette_score(X_sample, agg_labels))
        agg_db = float(davies_bouldin_score(X_sample, agg_labels))
        benchmarks.append(
            {
                "algorithm": "Hierarchical (Ward)",
                "params": f"k={k}",
                "n_clusters": k,
                "noise_pct": 0.0,
                "silhouette_score": round(agg_sil, 4),
                "davies_bouldin_index": round(agg_db, 4),
                "stability_ari": np.nan,
            }
        )

    dbscan = DBSCAN(eps=0.85, min_samples=25)
    db_labels = dbscan.fit_predict(X_sample)
    non_noise_mask = db_labels != -1
    n_db_clusters = len(set(db_labels[non_noise_mask]))
    noise_pct = float((~non_noise_mask).mean() * 100.0)
    if n_db_clusters >= 2 and int(non_noise_mask.sum()) > n_db_clusters:
        db_sil = float(silhouette_score(X_sample[non_noise_mask], db_labels[non_noise_mask]))
        db_db = float(davies_bouldin_score(X_sample[non_noise_mask], db_labels[non_noise_mask]))
    else:
        db_sil = np.nan
        db_db = np.nan

    benchmarks.append(
        {
            "algorithm": "DBSCAN",
            "params": "eps=0.85, min_samples=25",
            "n_clusters": n_db_clusters,
            "noise_pct": round(noise_pct, 2),
            "silhouette_score": round(db_sil, 4) if not np.isnan(db_sil) else np.nan,
            "davies_bouldin_index": round(db_db, 4) if not np.isnan(db_db) else np.nan,
            "stability_ari": np.nan,
        }
    )

    final_kmeans = KMeans(n_clusters=best_k, n_init=10, random_state=random_state)
    full_labels = final_kmeans.fit_predict(X_scaled)

    clustered = rfm_df.copy()
    clustered["cluster_id"] = full_labels

    profiles = (
        clustered.groupby("cluster_id", as_index=False)
        .agg(
            customer_count=("customer_unique_id", "count"),
            total_revenue=("monetary", "sum"),
            avg_recency_days=("recency_days", "mean"),
            avg_frequency=("frequency", "mean"),
            avg_monetary=("monetary", "mean"),
            avg_order_value=("avg_order_value", "mean"),
            avg_categories=("distinct_categories", "mean"),
        )
        .sort_values("avg_monetary", ascending=False)
        .reset_index(drop=True)
    )

    profiles["customer_share_pct"] = (profiles["customer_count"] / len(clustered) * 100.0).round(2)
    total_rev = float(clustered["monetary"].sum())
    profiles["revenue_share_pct"] = (
        (profiles["total_revenue"] / total_rev * 100.0).round(2) if total_rev > 0 else 0.0
    )

    median_recency = float(clustered["recency_days"].median())
    median_monetary = float(clustered["monetary"].median())
    labels_map: dict[int, str] = {}
    used_labels: set[str] = set()

    for _, row in profiles.iterrows():
        cid = int(row["cluster_id"])
        if float(row["avg_frequency"]) >= 1.5:
            base_label = "Multi-Order Loyalists"
        elif float(row["avg_recency_days"]) <= median_recency:
            base_label = "Recent Single-Order Buyers"
        elif float(row["avg_monetary"]) >= median_monetary:
            base_label = "Lapsed High-Ticket Buyers"
        else:
            base_label = "Lapsed Low-Spend Buyers"

        label = base_label if base_label not in used_labels else f"{base_label} (Tier {cid})"
        used_labels.add(label)
        labels_map[cid] = label

    profiles["cluster_label"] = profiles["cluster_id"].map(labels_map)
    clustered["cluster_label"] = clustered["cluster_id"].map(labels_map)

    for col in (
        "total_revenue",
        "avg_recency_days",
        "avg_frequency",
        "avg_monetary",
        "avg_order_value",
        "avg_categories",
    ):
        profiles[col] = profiles[col].round(2)

    return {
        "selected_k": best_k,
        "benchmarks": pd.DataFrame(benchmarks),
        "cluster_profiles": profiles,
        "clustered_customers": clustered,
    }


def compute_cohort_retention(
    engine: Engine,
    start_date: date | None = DEFAULT_ACTIVE_START,
    end_date: date | None = DEFAULT_ACTIVE_END,
    max_periods: int = 12,
) -> dict[str, pd.DataFrame]:
    """Compute monthly acquisition cohort sizes and period-by-period retention rates."""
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
        WITH customer_orders AS (
            SELECT DISTINCT
                c.customer_unique_id,
                DATE_TRUNC('month', o.order_purchase_timestamp)::DATE AS order_month
            FROM orders o
            INNER JOIN customers c ON o.customer_id = c.customer_id
            WHERE {where_clause}
        ),
        cohorts AS (
            SELECT
                customer_unique_id,
                MIN(order_month) AS cohort_month
            FROM customer_orders
            GROUP BY customer_unique_id
        ),
        cohort_activity AS (
            SELECT
                co.cohort_month,
                (
                    (
                        EXTRACT(YEAR FROM o.order_month)::INT
                        - EXTRACT(YEAR FROM co.cohort_month)::INT
                    ) * 12
                    + (
                        EXTRACT(MONTH FROM o.order_month)::INT
                        - EXTRACT(MONTH FROM co.cohort_month)::INT
                    )
                )::INT AS period_index,
                COUNT(DISTINCT o.customer_unique_id)::INT AS active_customers
            FROM customer_orders o
            INNER JOIN cohorts co ON o.customer_unique_id = co.customer_unique_id
            GROUP BY 1, 2
        ),
        cohort_sizes AS (
            SELECT cohort_month, COUNT(*)::INT AS cohort_size
            FROM cohorts
            GROUP BY cohort_month
        )
        SELECT
            ca.cohort_month,
            ca.period_index,
            cs.cohort_size,
            ca.active_customers,
            ROUND(
                (ca.active_customers::NUMERIC / cs.cohort_size * 100.0), 3
            )::FLOAT AS retention_rate_pct
        FROM cohort_activity ca
        INNER JOIN cohort_sizes cs ON ca.cohort_month = cs.cohort_month
        WHERE ca.period_index <= :max_periods
        ORDER BY ca.cohort_month ASC, ca.period_index ASC
        """
    )

    params["max_periods"] = max_periods
    long_df = pd.read_sql_query(query, engine, params=params)
    if long_df.empty:
        return {"long": long_df, "matrix": pd.DataFrame()}

    matrix = long_df.pivot(
        index="cohort_month", columns="period_index", values="retention_rate_pct"
    )
    return {"long": long_df, "matrix": matrix}


def identify_declining_customers(
    rfm_df: pd.DataFrame,
    inactive_threshold_days: int = 180,
    limit: int = 25,
) -> pd.DataFrame:
    """Identify previously repeat customers whose recency exceeds the inactivity threshold."""
    if rfm_df.empty:
        return pd.DataFrame()

    declining = (
        rfm_df[(rfm_df["frequency"] >= 2) & (rfm_df["recency_days"] >= inactive_threshold_days)]
        .sort_values(["monetary", "frequency"], ascending=[False, False])
        .head(limit)
        .reset_index(drop=True)
    )
    return declining[
        [
            "customer_unique_id",
            "state",
            "recency_days",
            "frequency",
            "monetary",
            "avg_order_value",
            "rfm_segment",
        ]
    ]


def evaluate_clv_feasibility(rfm_df: pd.DataFrame) -> dict[str, Any]:
    """Assess whether observed repeat-purchase depth justifies predictive CLV modeling."""
    total_customers = int(len(rfm_df))
    repeat_customers = int((rfm_df["frequency"] >= 2).sum()) if total_customers > 0 else 0
    repeat_rate_pct = (
        round(repeat_customers / total_customers * 100.0, 2) if total_customers > 0 else 0.0
    )
    avg_frequency = round(float(rfm_df["frequency"].mean()), 3) if total_customers > 0 else 0.0

    is_supported = repeat_rate_pct >= 15.0

    if is_supported:
        rationale = (
            f"Observed repeat purchase rate ({repeat_rate_pct:.2f}%) provides sufficient "
            "inter-purchase observations for probabilistic CLV modeling."
        )
    else:
        rationale = (
            f"Observed repeat purchase rate is {repeat_rate_pct:.2f}% "
            f"({repeat_customers:,} of {total_customers:,} unique customers placed >= 2 orders; "
            f"mean frequency {avg_frequency:.3f}). Because ~{100.0 - repeat_rate_pct:.1f}% of "
            "customers have zero inter-purchase intervals, forward-looking predictive CLV models "
            "cannot be reliably calibrated. The platform reports observed cumulative spend "
            "(Monetary) instead of speculative CLV projections."
        )

    return {
        "total_unique_customers": total_customers,
        "repeat_customers": repeat_customers,
        "repeat_rate_pct": repeat_rate_pct,
        "avg_frequency": avg_frequency,
        "is_predictive_clv_supported": is_supported,
        "rationale": rationale,
    }
