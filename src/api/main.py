"""FastAPI application factory, structured request logging, CORS, and error handlers."""

from __future__ import annotations

import logging
import time
from collections.abc import Awaitable, Callable

from fastapi import Depends, FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from src.api.dependencies import (
    get_anomaly_service,
    get_app_settings,
    get_artifact_repository,
    get_customer_service,
    get_db_repository,
    get_inventory_service,
    get_sales_service,
    get_supply_chain_service,
)
from src.api.exceptions import DomainAPIError
from src.api.repositories import DatabaseAnalyticsRepository, MLArtifactRepository
from src.api.routers import anomalies, customers, forecasting, inventory, monitoring, sales, supply_chain
from src.api.schemas import ErrorResponse, ExecutiveOverviewResponse, HealthResponse
from src.api.services import (
    AnomalyService,
    CustomerService,
    InventoryService,
    SalesService,
    SupplyChainService,
)
from src.config.settings import Settings, get_settings

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("supply_chain.api")


def create_app() -> FastAPI:
    """Construct and configure the versioned FastAPI application."""
    settings = get_settings()

    app = FastAPI(
        title="Predictive Intelligence & Supply Chain Analytics API",
        version="1.0.0",
        description=(
            "Versioned REST API separating observed descriptive analytics, "
            "walk-forward validated demand forecasts, anomaly investigation triggers, "
            "and explainable inventory recommendations."
        ),
        docs_url="/docs",
        redoc_url="/redoc",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def log_requests(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        start = time.perf_counter()
        response = await call_next(request)
        latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
        response.headers["X-Process-Time-Ms"] = str(latency_ms)
        logger.info(
            "method=%s path=%s status=%d latency_ms=%.2f",
            request.method,
            request.url.path,
            response.status_code,
            latency_ms,
        )
        return response

    @app.exception_handler(DomainAPIError)
    async def handle_domain_error(request: Request, exc: DomainAPIError) -> JSONResponse:
        payload = ErrorResponse(error_code=exc.error_code, message=exc.message)
        return JSONResponse(status_code=exc.status_code, content=payload.model_dump())

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        payload = ErrorResponse(
            error_code="validation_error",
            message="Request parameters failed schema validation.",
            detail=exc.errors(),
        )
        return JSONResponse(status_code=422, content=payload.model_dump())

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled exception on path=%s", request.url.path)
        payload = ErrorResponse(
            error_code="internal_server_error",
            message="An unexpected internal server error occurred.",
        )
        return JSONResponse(status_code=500, content=payload.model_dump())

    @app.get("/health", response_model=HealthResponse, tags=["Health"])
    def health_check(
        db_repo: DatabaseAnalyticsRepository = Depends(get_db_repository),
        artifact_repo: MLArtifactRepository = Depends(get_artifact_repository),
        cfg: Settings = Depends(get_app_settings),
    ) -> HealthResponse:
        db_ok = db_repo.check_connection()
        artifacts = artifact_repo.artifact_availability()
        overall = "ok" if (db_ok and all(artifacts.values())) else "degraded"
        return HealthResponse(
            status=overall,
            environment=cfg.app_env,
            database="ok" if db_ok else "unavailable",
            artifacts=artifacts,
        )

    @app.get("/api/v1/overview", response_model=ExecutiveOverviewResponse, tags=["Executive"])
    def executive_overview(
        sales_svc: SalesService = Depends(get_sales_service),
        customer_svc: CustomerService = Depends(get_customer_service),
        sc_svc: SupplyChainService = Depends(get_supply_chain_service),
        inv_svc: InventoryService = Depends(get_inventory_service),
        anom_svc: AnomalyService = Depends(get_anomaly_service),
    ) -> ExecutiveOverviewResponse:
        return ExecutiveOverviewResponse(
            sales=sales_svc.get_overview(),
            customers=customer_svc.get_metrics(),
            supply_chain=sc_svc.get_risks(limit=5)["summary"],
            inventory=inv_svc.get_overview(),
            anomalies=anom_svc.get_summary(),
        )

    app.include_router(sales.router)
    app.include_router(customers.router)
    app.include_router(forecasting.router)
    app.include_router(inventory.router)
    app.include_router(supply_chain.router)
    app.include_router(anomalies.router)
    app.include_router(monitoring.router)

    return app


app = create_app()
