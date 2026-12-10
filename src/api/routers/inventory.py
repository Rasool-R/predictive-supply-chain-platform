"""Inventory risk and explainable recommendation REST endpoints (`/api/v1/inventory/...`)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query

from src.api.dependencies import get_inventory_service
from src.api.schemas import InventoryOverviewResponse, PaginatedResponse
from src.api.services import InventoryService

router = APIRouter(prefix="/api/v1/inventory", tags=["Inventory Management"])


@router.get("/overview", response_model=InventoryOverviewResponse)
def inventory_overview(
    service: InventoryService = Depends(get_inventory_service),
) -> InventoryOverviewResponse:
    return InventoryOverviewResponse(overview=service.get_overview())


@router.get("/risks", response_model=PaginatedResponse)
def inventory_risks(
    stockout_risk: str | None = Query(default=None),
    overstock_risk: str | None = Query(default=None),
    category: str | None = Query(default=None),
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    service: InventoryService = Depends(get_inventory_service),
) -> PaginatedResponse:
    items, pagination = service.get_risks(
        stockout_risk=stockout_risk,
        overstock_risk=overstock_risk,
        category=category,
        limit=limit,
        offset=offset,
    )
    return PaginatedResponse(
        analytical_layer="recommendation",
        data_provenance="synthetic_simulation",
        pagination=pagination,
        items=items,
    )


@router.get("/recommendations", response_model=PaginatedResponse)
def inventory_recommendations(
    action: str | None = Query(default=None),
    category: str | None = Query(default=None),
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    service: InventoryService = Depends(get_inventory_service),
) -> PaginatedResponse:
    items, pagination = service.get_recommendations(
        action=action,
        category=category,
        limit=limit,
        offset=offset,
    )
    return PaginatedResponse(
        analytical_layer="recommendation",
        data_provenance="synthetic_simulation",
        pagination=pagination,
        items=items,
    )


@router.get("/{product_id}")
def inventory_product_detail(
    product_id: str,
    service: InventoryService = Depends(get_inventory_service),
) -> dict[str, Any]:
    return {
        "analytical_layer": "recommendation",
        "item": service.get_product_detail(product_id=product_id),
    }
