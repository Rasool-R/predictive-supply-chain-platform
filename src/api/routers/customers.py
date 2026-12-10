"""Customer behavior, RFM segmentation, and cohort REST endpoints (`/api/v1/customers/...`)."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query

from src.analytics.sales import DEFAULT_ACTIVE_END, DEFAULT_ACTIVE_START
from src.api.dependencies import get_customer_service
from src.api.schemas import (
    CustomerCohortsResponse,
    CustomerMetricsResponse,
    CustomerRetentionResponse,
    CustomerSegmentsResponse,
)
from src.api.services import CustomerService

router = APIRouter(prefix="/api/v1/customers", tags=["Customer Analytics"])


@router.get("/metrics", response_model=CustomerMetricsResponse)
def customer_metrics(
    start_date: date | None = Query(default=DEFAULT_ACTIVE_START),
    end_date: date | None = Query(default=DEFAULT_ACTIVE_END),
    service: CustomerService = Depends(get_customer_service),
) -> CustomerMetricsResponse:
    data = service.get_metrics(start_date=start_date, end_date=end_date)
    return CustomerMetricsResponse(**data)


@router.get("/segments", response_model=CustomerSegmentsResponse)
def customer_segments(
    start_date: date | None = Query(default=DEFAULT_ACTIVE_START),
    end_date: date | None = Query(default=DEFAULT_ACTIVE_END),
    include_clustering: bool = Query(default=False),
    service: CustomerService = Depends(get_customer_service),
) -> CustomerSegmentsResponse:
    data = service.get_segments(
        start_date=start_date,
        end_date=end_date,
        include_clustering=include_clustering,
    )
    return CustomerSegmentsResponse(**data)


@router.get("/cohorts", response_model=CustomerCohortsResponse)
def customer_cohorts(
    start_date: date | None = Query(default=DEFAULT_ACTIVE_START),
    end_date: date | None = Query(default=DEFAULT_ACTIVE_END),
    max_periods: int = Query(default=12, ge=1, le=24),
    service: CustomerService = Depends(get_customer_service),
) -> CustomerCohortsResponse:
    data = service.get_cohorts(
        start_date=start_date, end_date=end_date, max_periods=max_periods
    )
    return CustomerCohortsResponse(**data)


@router.get("/retention", response_model=CustomerRetentionResponse)
def customer_retention(
    start_date: date | None = Query(default=DEFAULT_ACTIVE_START),
    end_date: date | None = Query(default=DEFAULT_ACTIVE_END),
    inactive_threshold_days: int = Query(default=180, ge=30, le=730),
    limit: int = Query(default=25, ge=1, le=100),
    service: CustomerService = Depends(get_customer_service),
) -> CustomerRetentionResponse:
    data = service.get_retention(
        start_date=start_date,
        end_date=end_date,
        inactive_threshold_days=inactive_threshold_days,
        limit=limit,
    )
    return CustomerRetentionResponse(**data)
