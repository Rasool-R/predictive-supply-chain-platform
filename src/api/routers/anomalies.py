"""Anomaly monitoring REST endpoints (`/api/v1/anomalies/...`)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from src.api.dependencies import get_anomaly_service
from src.api.schemas import AnomalySummaryResponse, PaginatedResponse
from src.api.services import AnomalyService

router = APIRouter(prefix="/api/v1/anomalies", tags=["Anomaly Monitoring"])


@router.get("/summary", response_model=AnomalySummaryResponse)
def anomalies_summary(
    service: AnomalyService = Depends(get_anomaly_service),
) -> AnomalySummaryResponse:
    return AnomalySummaryResponse(summary=service.get_summary())


@router.get("", response_model=PaginatedResponse)
def list_anomalies(
    domain: str = Query(default="all"),
    severity: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    service: AnomalyService = Depends(get_anomaly_service),
) -> PaginatedResponse:
    items, pagination, provenance = service.list_anomalies(
        domain=domain, severity=severity, limit=limit, offset=offset
    )
    return PaginatedResponse(
        analytical_layer="predicted",
        data_provenance=provenance,
        pagination=pagination,
        items=items,
    )
