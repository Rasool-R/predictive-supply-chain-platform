"""MLOps monitoring & Model Registry REST endpoints (`/api/v1/monitoring/...`)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from src.api.dependencies import get_monitoring_service
from src.api.schemas import MonitoringStatusResponse, PaginatedResponse
from src.api.services import MonitoringService

router = APIRouter(prefix="/api/v1/monitoring", tags=["MLOps & Model Monitoring"])


@router.get("/status", response_model=MonitoringStatusResponse)
def monitoring_status(
    service: MonitoringService = Depends(get_monitoring_service),
) -> MonitoringStatusResponse:
    return MonitoringStatusResponse(**service.get_status())


@router.get("/drift", response_model=PaginatedResponse)
def monitoring_drift(
    drift_level: str | None = Query(default=None),
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    service: MonitoringService = Depends(get_monitoring_service),
) -> PaginatedResponse:
    items, pagination = service.get_drift_series(
        drift_level=drift_level, limit=limit, offset=offset
    )
    return PaginatedResponse(
        analytical_layer="predicted",
        data_provenance="observed_real",
        pagination=pagination,
        items=items,
    )
