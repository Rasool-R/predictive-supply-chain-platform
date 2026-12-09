"""Tests for RFM segmentation, clustering evaluation, cohort retention, and CLV guardrails."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.analytics.customers import (
    compute_cohort_retention,
    compute_customer_rfm,
    evaluate_clv_feasibility,
    identify_declining_customers,
    run_customer_clustering,
    summarize_rfm_segments,
)
from src.db.session import engine


def _synthetic_rfm_sample(n_rows: int = 120) -> pd.DataFrame:
    rng = np.random.default_rng(7)
    freqs = rng.choice([1, 1, 1, 2, 3, 4], size=n_rows)
    recency = rng.uniform(5, 450, size=n_rows).round(1)
    monetary = (freqs * rng.uniform(40, 350, size=n_rows)).round(2)
    df = pd.DataFrame(
        {
            "customer_unique_id": [f"cust_{i}" for i in range(n_rows)],
            "state": rng.choice(["SP", "RJ", "MG"], size=n_rows),
            "recency_days": recency,
            "frequency": freqs,
            "monetary": monetary,
            "avg_order_value": (monetary / freqs).round(2),
            "distinct_categories": np.minimum(freqs, rng.integers(1, 4, size=n_rows)),
            "r_score": rng.integers(1, 6, size=n_rows),
            "f_score": np.where(freqs >= 2, 3, 1),
            "m_score": rng.integers(1, 6, size=n_rows),
            "rfm_segment": np.where(freqs >= 2, "Loyal Repeat Buyers", "Dormant One-Time"),
        }
    )
    return df


def test_clustering_produces_valid_metrics_and_profiles() -> None:
    sample = _synthetic_rfm_sample(150)
    res = run_customer_clustering(sample, k_candidates=(3, 4), eval_sample_size=150)
    assert res["selected_k"] in (3, 4)
    assert not res["benchmarks"].empty
    assert len(res["cluster_profiles"]) == res["selected_k"]
    assert res["cluster_profiles"]["customer_share_pct"].sum() == pytest.approx(100.0, abs=0.1)
    assert len(res["clustered_customers"]) == len(sample)


def test_clv_feasibility_guardrail_rejects_low_repeat_datasets() -> None:
    low_repeat = _synthetic_rfm_sample(100)
    low_repeat["frequency"] = 1
    low_repeat.loc[:1, "frequency"] = 2  # 2% repeat rate
    assessment = evaluate_clv_feasibility(low_repeat)
    assert assessment["is_predictive_clv_supported"] is False
    assert assessment["repeat_rate_pct"] == 2.0


def test_customer_rfm_and_cohorts_on_postgres() -> None:
    rfm = compute_customer_rfm(engine)
    assert len(rfm) > 90000
    assert (rfm["frequency"] >= 1).all()
    assert (rfm["monetary"] > 0).all()

    summary = summarize_rfm_segments(rfm)
    assert summary["customer_share_pct"].sum() == pytest.approx(100.0, abs=0.1)
    assert summary["revenue_share_pct"].sum() == pytest.approx(100.0, abs=0.1)

    clv_check = evaluate_clv_feasibility(rfm)
    assert clv_check["is_predictive_clv_supported"] is False

    cohorts = compute_cohort_retention(engine, max_periods=6)
    matrix = cohorts["matrix"]
    assert not matrix.empty
    # Month 0 retention must always be 100%
    assert (matrix[0].dropna() == 100.0).all()

    declining = identify_declining_customers(rfm, inactive_threshold_days=180, limit=10)
    assert len(declining) <= 10
    if not declining.empty:
        assert (declining["frequency"] >= 2).all()
        assert (declining["recency_days"] >= 180).all()
