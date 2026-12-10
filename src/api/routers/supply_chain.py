"""Supplier performance and supply chain risk REST endpoints."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query

from src.analytics.sales import DEFAULT_ACTIVE_END, DEFAULT_ACTIVE_START
from src.api.dependencies import get_supply_chain_service
from src.api.schemas import PaginatedResponse, SupplyChainRisksResponse
from src.api.services import SupplyChainService

router = APIRouter(prefix="/api/v1", tags=["Supply Chain Analytics"])


@router.get("/suppliers", response_model=PaginatedResponse)
def list_suppliers(
    start_date: date | None = Query(default=DEFAULT_ACTIVE_START),
    end_date: date | None = Query(default=DEFAULT_ACTIVE_END),
    min_delivered_orders: int = Query(default=20, ge=1, le=1000),
    risk_tier: str | None = Query(default=None),
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    service: SupplyChainService = Depends(get_supply_chain_service),
) -> PaginatedResponse:
    items, pagination = service.list_suppliers(
        start_date=start_date,
        end_date=end_date,
        min_delivered_orders=min_delivered_orders,
        risk_tier=risk_tier,
        limit=limit,
        offset=offset,
    )
    return PaginatedResponse(
        analytical_layer="observed",
        data_provenance="observed_real",
        pagination=pagination,
        items=items,
    )


@router.get("/suppliers/performance", response_model=PaginatedResponse)
def supplier_performance(
    start_date: date | None = Query(default=DEFAULT_ACTIVE_START),
    end_date: date | None = Query(default=DEFAULT_ACTIVE_END),
    min_delivered_orders: int = Query(default=20, ge=1, le=1000),
    risk_tier: str | None = Query(default=None),
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    service: SupplyChainService = Depends(get_supply_chain_service),
) -> PaginatedResponse:
    items, pagination = service.list_suppliers(
        start_date=start_date,
        end_date=end_date,
        min_delivered_orders=min_delivered_orders,
        risk_tier=risk_tier,
        limit=limit,
        offset=offset,
    )
    return PaginatedResponse(
        analytical_layer="observed",
        data_provenance="observed_real",
        pagination=pagination,
        items=items,
    )


@router.get("/supply-chain/risks", response_model=SupplyChainRisksResponse)
def supply_chain_risks(
    start_date: date | None = Query(default=DEFAULT_ACTIVE_START),
    end_date: date | None = Query(default=DEFAULT_ACTIVE_END),
    min_delivered_orders: int = Query(default=20, ge=1, le=1000),
    limit: int = Query(default=15, ge=1, le=100),
    service: SupplyChainService = Depends(get_supply_chain_service),
) -> SupplyChainRisksResponse:
    data = service.get_risks(
        start_date=start_date,
        end_date=end_date,
        min_delivered_orders=min_delivered_orders,
        limit=limit,
    )
    return SupplyChainRisksResponse(**data)
