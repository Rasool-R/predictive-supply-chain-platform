"""FastAPI dependency injection providers for repositories and domain services."""

from __future__ import annotations

from functools import lru_cache

from fastapi import Depends

from src.api.repositories import DatabaseAnalyticsRepository, MLArtifactRepository
from src.api.services import (
    AnomalyService,
    CustomerService,
    ForecastingService,
    InventoryService,
    MonitoringService,
    SalesService,
    SupplyChainService,
)
from src.config.settings import Settings, get_settings
from src.db.session import engine


@lru_cache(maxsize=1)
def get_db_repository() -> DatabaseAnalyticsRepository:
    return DatabaseAnalyticsRepository(engine=engine)


@lru_cache(maxsize=1)
def get_artifact_repository() -> MLArtifactRepository:
    settings = get_settings()
    return MLArtifactRepository(processed_dir=settings.processed_data_dir)


def get_sales_service(
    db_repo: DatabaseAnalyticsRepository = Depends(get_db_repository),
) -> SalesService:
    return SalesService(db_repo=db_repo)


def get_customer_service(
    db_repo: DatabaseAnalyticsRepository = Depends(get_db_repository),
) -> CustomerService:
    return CustomerService(db_repo=db_repo)


def get_forecasting_service(
    db_repo: DatabaseAnalyticsRepository = Depends(get_db_repository),
    artifact_repo: MLArtifactRepository = Depends(get_artifact_repository),
) -> ForecastingService:
    return ForecastingService(db_repo=db_repo, artifact_repo=artifact_repo)


@lru_cache(maxsize=1)
def get_inventory_service() -> InventoryService:
    return InventoryService(
        db_repo=get_db_repository(),
        artifact_repo=get_artifact_repository(),
    )


def get_supply_chain_service(
    db_repo: DatabaseAnalyticsRepository = Depends(get_db_repository),
) -> SupplyChainService:
    return SupplyChainService(db_repo=db_repo)


def get_anomaly_service(
    artifact_repo: MLArtifactRepository = Depends(get_artifact_repository),
) -> AnomalyService:
    return AnomalyService(artifact_repo=artifact_repo)


def get_app_settings() -> Settings:
    return get_settings()


def get_monitoring_service(
    artifact_repo: MLArtifactRepository = Depends(get_artifact_repository),
) -> MonitoringService:
    return MonitoringService(artifact_repo=artifact_repo)
