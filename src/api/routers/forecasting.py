"""Demand forecasting & model evaluation REST endpoints (`/api/v1/forecasts/...`)."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Query

from src.api.dependencies import get_forecasting_service
from src.api.schemas import (
    ForecastEvaluationResponse,
    ForecastModelsResponse,
    PaginatedResponse,
    TargetForecastResponse,
)
from src.api.services import ForecastingService

router = APIRouter(prefix="/api/v1/forecasts", tags=["Demand Forecasting"])


@router.get("", response_model=PaginatedResponse)
def list_forecasts(
    model_name: Literal["PatchTST", "XGBoost"] = Query(default="PatchTST"),
    series_id: str | None = Query(default=None),
    horizon_days: int = Query(default=28, ge=1, le=28),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    service: ForecastingService = Depends(get_forecasting_service),
) -> PaginatedResponse:
    items, pagination = service.list_forecasts(
        model_name=model_name,
        series_id=series_id,
        horizon_days=horizon_days,
        limit=limit,
        offset=offset,
    )
    return PaginatedResponse(
        analytical_layer="predicted",
        data_provenance="observed_real",
        pagination=pagination,
        items=items,
    )


@router.get("/models", response_model=ForecastModelsResponse)
def forecast_models(
    service: ForecastingService = Depends(get_forecasting_service),
) -> ForecastModelsResponse:
    return ForecastModelsResponse(**service.list_models())


@router.get("/evaluation", response_model=ForecastEvaluationResponse)
def forecast_evaluation(
    service: ForecastingService = Depends(get_forecasting_service),
) -> ForecastEvaluationResponse:
    return ForecastEvaluationResponse(**service.get_evaluation())


@router.get("/{product_id}", response_model=TargetForecastResponse)
def target_forecast(
    product_id: str,
    model_name: Literal["PatchTST", "XGBoost"] = Query(default="PatchTST"),
    horizon_days: int = Query(default=28, ge=1, le=28),
    lookback_days: int = Query(default=90, ge=14, le=365),
    service: ForecastingService = Depends(get_forecasting_service),
) -> TargetForecastResponse:
    data = service.get_target_forecast(
        target_id=product_id,
        model_name=model_name,
        horizon_days=horizon_days,
        lookback_days=lookback_days,
    )
    return TargetForecastResponse(**data)
