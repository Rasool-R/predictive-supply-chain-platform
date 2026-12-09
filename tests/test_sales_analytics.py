"""Tests for sales analytics calculations and PostgreSQL descriptive queries."""

from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd
import pytest

from src.analytics.fulfillment_eda import (
    get_customer_frequency_distribution,
    get_delivery_performance_summary,
    get_demand_sparsity_profile,
)
from src.analytics.sales import (
    compute_pareto_shares,
    compute_period_growth,
    get_category_performance,
    get_product_ranking,
    get_regional_sales,
    get_revenue_trends,
    get_sales_overview,
    get_seasonality_profile,
)
from src.db.session import engine


def test_compute_period_growth_handles_zero_and_first_period() -> None:
    s = pd.Series([100.0, 150.0, 0.0, 50.0])
    growth = compute_period_growth(s)
    assert np.isnan(growth.iloc[0])
    assert growth.iloc[1] == 50.0
    assert growth.iloc[2] == -100.0
    assert np.isnan(growth.iloc[3])


def test_compute_pareto_shares_sums_to_100_and_handles_zero_total() -> None:
    share, cum = compute_pareto_shares(pd.Series([60.0, 30.0, 10.0]))
    assert list(share) == [60.0, 30.0, 10.0]
    assert list(cum) == [60.0, 90.0, 100.0]

    zero_share, zero_cum = compute_pareto_shares(pd.Series([0.0, 0.0]))
    assert list(zero_share) == [0.0, 0.0]
    assert list(zero_cum) == [0.0, 0.0]


def test_get_revenue_trends_rejects_invalid_granularity() -> None:
    with pytest.raises(ValueError, match="Unsupported granularity"):
        get_revenue_trends(engine, granularity="quarter")  # type: ignore[arg-type]


def test_sales_overview_reconciles_gmv_and_aov_on_postgres() -> None:
    overview = get_sales_overview(engine)
    assert overview["order_count"] > 90000
    assert overview["net_revenue"] > 0
    assert overview["gmv"] == pytest.approx(overview["net_revenue"] + overview["total_freight"], abs=0.05)
    expected_aov = round(overview["net_revenue"] / overview["order_count"], 2)
    assert overview["aov"] == pytest.approx(expected_aov, abs=0.01)


def test_revenue_trends_chronological_across_granularities() -> None:
    for gran in ("day", "week", "month"):
        df = get_revenue_trends(engine, granularity=gran)
        assert not df.empty
        assert df["period_start"].is_monotonic_increasing
        assert (df["net_revenue"] >= 0).all()

    monthly = get_revenue_trends(engine, granularity="month")
    assert len(monthly) == 20  # 2017-01 through 2018-08 inclusive


def test_category_product_and_regional_analytics() -> None:
    cats = get_category_performance(engine, limit=None)
    assert not cats.empty
    assert cats["revenue_share_pct"].sum() == pytest.approx(100.0, abs=0.5)
    assert cats["cumulative_share_pct"].iloc[-1] == pytest.approx(100.0, abs=0.1)

    top_prods = get_product_ranking(engine, limit=10)
    assert len(top_prods) == 10
    assert top_prods["net_revenue"].is_monotonic_decreasing

    regions = get_regional_sales(engine)
    assert not regions.empty
    assert regions.iloc[0]["state"] == "SP"


def test_seasonality_fulfillment_and_sparsity_analytics() -> None:
    season = get_seasonality_profile(engine, start_date=date(2017, 1, 1), end_date=date(2018, 8, 31))
    assert len(season["day_of_week"]) == 7
    assert len(season["month_of_year"]) == 12

    delivery = get_delivery_performance_summary(engine)
    assert delivery["delivered_orders"] > 90000
    assert 0.0 < delivery["otd_rate_pct"] <= 100.0

    freq = get_customer_frequency_distribution(engine)
    assert freq["customer_share_pct"].sum() == pytest.approx(100.0, abs=0.1)

    sparsity = get_demand_sparsity_profile(engine)
    assert sparsity["total_active_skus"] > 30000
    assert sparsity["categories_with_at_least_1000_units"] > 10
