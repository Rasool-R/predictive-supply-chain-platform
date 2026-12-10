"""Sales analytics REST endpoints (`/api/v1/sales/...`)."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query

from src.analytics.sales import DEFAULT_ACTIVE_END, DEFAULT_ACTIVE_START, Granularity
from src.api.dependencies import get_sales_service
from src.api.schemas import (
    PaginatedResponse,
    SalesOverviewResponse,
    SalesTrendsResponse,
    SeasonalityResponse,
)
from src.api.services import SalesService

router = APIRouter(prefix="/api/v1/sales", tags=["Sales Analytics"])


@router.get("/overview", response_model=SalesOverviewResponse)
def sales_overview(
    start_date: date | None = Query(default=DEFAULT_ACTIVE_START),
    end_date: date | None = Query(default=DEFAULT_ACTIVE_END),
    service: SalesService = Depends(get_sales_service),
) -> SalesOverviewResponse:
    data = service.get_overview(start_date=start_date, end_date=end_date)
    return SalesOverviewResponse(**data)


@router.get("/trends", response_model=SalesTrendsResponse)
def sales_trends(
    granularity: Granularity = Query(default="month"),
    start_date: date | None = Query(default=DEFAULT_ACTIVE_START),
    end_date: date | None = Query(default=DEFAULT_ACTIVE_END),
    service: SalesService = Depends(get_sales_service),
) -> SalesTrendsResponse:
    data = service.get_trends(
        granularity=granularity, start_date=start_date, end_date=end_date
    )
    return SalesTrendsResponse(**data)


@router.get("/seasonality", response_model=SeasonalityResponse)
def sales_seasonality(
    start_date: date | None = Query(default=DEFAULT_ACTIVE_START),
    end_date: date | None = Query(default=DEFAULT_ACTIVE_END),
    service: SalesService = Depends(get_sales_service),
) -> SeasonalityResponse:
    data = service.get_seasonality(start_date=start_date, end_date=end_date)
    return SeasonalityResponse(**data)


@router.get("/categories", response_model=PaginatedResponse)
def sales_categories(
    start_date: date | None = Query(default=DEFAULT_ACTIVE_START),
    end_date: date | None = Query(default=DEFAULT_ACTIVE_END),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    service: SalesService = Depends(get_sales_service),
) -> PaginatedResponse:
    items, pagination = service.get_categories(
        start_date=start_date, end_date=end_date, limit=limit, offset=offset
    )
    return PaginatedResponse(
        analytical_layer="observed",
        data_provenance="observed_real",
        pagination=pagination,
        items=items,
    )


@router.get("/products", response_model=PaginatedResponse)
def sales_products(
    start_date: date | None = Query(default=DEFAULT_ACTIVE_START),
    end_date: date | None = Query(default=DEFAULT_ACTIVE_END),
    category: str | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    service: SalesService = Depends(get_sales_service),
) -> PaginatedResponse:
    items, pagination = service.get_products(
        start_date=start_date,
        end_date=end_date,
        category=category,
        limit=limit,
        offset=offset,
    )
    return PaginatedResponse(
        analytical_layer="observed",
        data_provenance="observed_real",
        pagination=pagination,
        items=items,
    )


@router.get("/regions", response_model=PaginatedResponse)
def sales_regions(
    start_date: date | None = Query(default=DEFAULT_ACTIVE_START),
    end_date: date | None = Query(default=DEFAULT_ACTIVE_END),
    limit: int = Query(default=30, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    service: SalesService = Depends(get_sales_service),
) -> PaginatedResponse:
    items, pagination = service.get_regions(
        start_date=start_date, end_date=end_date, limit=limit, offset=offset
    )
    return PaginatedResponse(
        analytical_layer="observed",
        data_provenance="observed_real",
        pagination=pagination,
        items=items,
    )
