"""Pydantic v2 response contracts, pagination envelopes, and error models."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

AnalyticalLayer = Literal["observed", "predicted", "recommendation"]


class ErrorResponse(BaseModel):
    """Consistent structured error envelope returned by all error handlers."""

    error_code: str
    message: str
    detail: Any | None = None


class PaginationMeta(BaseModel):
    """Offset/limit pagination metadata."""

    total: int = Field(ge=0)
    limit: int = Field(ge=1)
    offset: int = Field(ge=0)
    has_more: bool


class PaginatedResponse(BaseModel):
    """Generic paginated list response with analytical layer and data provenance."""

    analytical_layer: AnalyticalLayer
    data_provenance: str
    pagination: PaginationMeta
    items: list[dict[str, Any]]


class HealthResponse(BaseModel):
    """Service readiness and dependency health response."""

    status: Literal["ok", "degraded"]
    environment: str
    database: Literal["ok", "unavailable"]
    artifacts: dict[str, bool]


class ExecutiveOverviewResponse(BaseModel):
    """Consolidated cross-domain summary for the Executive Overview dashboard."""

    sales: dict[str, Any]
    customers: dict[str, Any]
    supply_chain: dict[str, Any]
    inventory: dict[str, Any]
    anomalies: dict[str, Any]


class SalesOverviewResponse(BaseModel):
    """Headline observed sales KPIs."""

    analytical_layer: Literal["observed"] = "observed"
    data_provenance: Literal["observed_real"] = "observed_real"
    start_date: str | None
    end_date: str | None
    net_revenue: float
    total_freight: float
    gmv: float
    order_count: int
    unit_volume: int
    unique_customers: int
    active_products: int
    aov: float
    avg_items_per_order: float


class SalesTrendsResponse(BaseModel):
    """Observed revenue and order volume trends."""

    analytical_layer: Literal["observed"] = "observed"
    data_provenance: Literal["observed_real"] = "observed_real"
    granularity: Literal["day", "week", "month"]
    start_date: str | None
    end_date: str | None
    points: list[dict[str, Any]]


class SeasonalityResponse(BaseModel):
    """Day-of-week, month-of-year, and holiday seasonality summaries."""

    analytical_layer: Literal["observed"] = "observed"
    data_provenance: Literal["observed_real"] = "observed_real"
    day_of_week: list[dict[str, Any]]
    month_of_year: list[dict[str, Any]]
    holiday_vs_regular: list[dict[str, Any]]


class CustomerMetricsResponse(BaseModel):
    """Observed customer repeat behavior and CLV feasibility assessment."""

    analytical_layer: Literal["observed"] = "observed"
    data_provenance: Literal["observed_real"] = "observed_real"
    total_unique_customers: int
    repeat_customers: int
    repeat_rate_pct: float
    avg_frequency: float
    is_predictive_clv_supported: bool
    rationale: str


class CustomerSegmentsResponse(BaseModel):
    """Observed RFM segmentation and optional unsupervised clustering profiles."""

    analytical_layer: Literal["observed"] = "observed"
    data_provenance: Literal["observed_real"] = "observed_real"
    rfm_segments: list[dict[str, Any]]
    clustering_selected_k: int | None = None
    clustering_benchmarks: list[dict[str, Any]] | None = None
    cluster_profiles: list[dict[str, Any]] | None = None


class CustomerCohortsResponse(BaseModel):
    """Monthly acquisition cohort retention data."""

    analytical_layer: Literal["observed"] = "observed"
    data_provenance: Literal["observed_real"] = "observed_real"
    max_periods: int
    records: list[dict[str, Any]]


class CustomerRetentionResponse(BaseModel):
    """Repeat purchase retention summary and at-risk repeat customer list."""

    analytical_layer: Literal["observed"] = "observed"
    data_provenance: Literal["observed_real"] = "observed_real"
    repeat_rate_pct: float
    inactive_threshold_days: int
    at_risk_customers: list[dict[str, Any]]


class ForecastModelsResponse(BaseModel):
    """Registered forecasting models and available series catalog."""

    analytical_layer: Literal["predicted"] = "predicted"
    models: list[dict[str, Any]]
    available_series: list[str]


class ForecastEvaluationResponse(BaseModel):
    """Walk-forward backtest benchmark metrics across forecasting models."""

    analytical_layer: Literal["predicted"] = "predicted"
    data_provenance: Literal["observed_real"] = "observed_real"
    category_benchmark: list[dict[str, Any]]
    marketplace_benchmark: list[dict[str, Any]]
    horizon_breakdown: list[dict[str, Any]]


class TargetForecastResponse(BaseModel):
    """Historical observed demand paired with multi-horizon predictions for a target."""

    analytical_layer: Literal["predicted"] = "predicted"
    target_id: str
    target_type: Literal["marketplace", "category", "product"]
    resolved_series_id: str
    model_name: str
    scale_factor: float
    historical: list[dict[str, Any]]
    forecast: list[dict[str, Any]]


class InventoryOverviewResponse(BaseModel):
    """Aggregated inventory health and risk overview with explicit provenance."""

    analytical_layer: Literal["recommendation"] = "recommendation"
    overview: dict[str, Any]


class SupplyChainRisksResponse(BaseModel):
    """Network-wide observed supplier reliability and high-risk supplier breakdown."""

    analytical_layer: Literal["observed"] = "observed"
    data_provenance: Literal["observed_real"] = "observed_real"
    summary: dict[str, Any]
    high_risk_suppliers: list[dict[str, Any]]


class AnomalySummaryResponse(BaseModel):
    """Cross-domain anomaly counts and investigation-trigger governance notice."""

    analytical_layer: Literal["predicted"] = "predicted"
    summary: dict[str, Any]


class MonitoringStatusResponse(BaseModel):
    """Operational MLOps monitoring report and active Model Registry metadata."""

    analytical_layer: Literal["predicted"] = "predicted"
    generated_at_utc: str
    overall_status: Literal["PASS", "WARN", "FAIL"]
    dataset_fingerprint: dict[str, Any]
    data_quality: dict[str, Any]
    data_drift: dict[str, Any]
    forecast_degradation: dict[str, Any]
    latency_benchmarks: dict[str, Any]
    mlflow_runs: dict[str, str] = Field(default_factory=dict)
    model_registry: dict[str, Any] | None = None
