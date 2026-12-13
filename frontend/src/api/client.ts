import type {
  AnomalyRecord,
  AnomalySummaryPayload,
  CategoryPerformanceRow,
  CustomerCohortsResponse,
  CustomerMetrics,
  CustomerRetentionResponse,
  CustomerSegmentsResponse,
  ExecutiveOverviewResponse,
  ForecastEvaluationResponse,
  ForecastModelsResponse,
  HealthResponse,
  InventoryOverviewMetrics,
  InventoryRecommendationDetail,
  InventorySkuRiskRow,
  PaginatedResponse,
  ProductRankingRow,
  RegionalSalesRow,
  SalesOverview,
  SalesTrendsResponse,
  SeasonalityResponse,
  SupplierPerformanceRow,
  SupplyChainRisksResponse,
  TargetForecastResponse,
  MonitoringStatusResponse,
} from "./types";

const BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? "").replace(/\/$/, "");

function buildUrl(
  path: string,
  params?: Record<string, string | number | boolean | undefined | null>
): string {
  const url = `${BASE_URL}${path}`;
  if (!params) return url;
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== "") {
      search.set(key, String(value));
    }
  }
  const qs = search.toString();
  return qs ? `${url}?${qs}` : url;
}

async function fetchJson<T>(
  path: string,
  params?: Record<string, string | number | boolean | undefined | null>
): Promise<T> {
  const response = await fetch(buildUrl(path, params), {
    headers: { Accept: "application/json" },
  });
  if (!response.ok) {
    let message = `Request failed with status ${response.status}`;
    try {
      const errBody = (await response.json()) as { message?: string };
      if (errBody.message) message = errBody.message;
    } catch {
      // keep default HTTP status message
    }
    throw new Error(message);
  }
  return (await response.json()) as T;
}

export const apiClient = {
  getHealth: () => fetchJson<HealthResponse>("/health"),

  getExecutiveOverview: () => fetchJson<ExecutiveOverviewResponse>("/api/v1/overview"),

  getSalesOverview: (startDate?: string, endDate?: string) =>
    fetchJson<SalesOverview>("/api/v1/sales/overview", {
      start_date: startDate,
      end_date: endDate,
    }),

  getSalesTrends: (
    granularity: "day" | "week" | "month",
    startDate?: string,
    endDate?: string
  ) =>
    fetchJson<SalesTrendsResponse>("/api/v1/sales/trends", {
      granularity,
      start_date: startDate,
      end_date: endDate,
    }),

  getSalesSeasonality: (startDate?: string, endDate?: string) =>
    fetchJson<SeasonalityResponse>("/api/v1/sales/seasonality", {
      start_date: startDate,
      end_date: endDate,
    }),

  getSalesCategories: (startDate?: string, endDate?: string, limit = 20, offset = 0) =>
    fetchJson<PaginatedResponse<CategoryPerformanceRow>>("/api/v1/sales/categories", {
      start_date: startDate,
      end_date: endDate,
      limit,
      offset,
    }),

  getSalesProducts: (
    startDate?: string,
    endDate?: string,
    category?: string,
    limit = 20,
    offset = 0
  ) =>
    fetchJson<PaginatedResponse<ProductRankingRow>>("/api/v1/sales/products", {
      start_date: startDate,
      end_date: endDate,
      category,
      limit,
      offset,
    }),

  getSalesRegions: (startDate?: string, endDate?: string, limit = 30) =>
    fetchJson<PaginatedResponse<RegionalSalesRow>>("/api/v1/sales/regions", {
      start_date: startDate,
      end_date: endDate,
      limit,
    }),

  getCustomerMetrics: (startDate?: string, endDate?: string) =>
    fetchJson<CustomerMetrics>("/api/v1/customers/metrics", {
      start_date: startDate,
      end_date: endDate,
    }),

  getCustomerSegments: (startDate?: string, endDate?: string, includeClustering = false) =>
    fetchJson<CustomerSegmentsResponse>("/api/v1/customers/segments", {
      start_date: startDate,
      end_date: endDate,
      include_clustering: includeClustering,
    }),

  getCustomerCohorts: (startDate?: string, endDate?: string, maxPeriods = 10) =>
    fetchJson<CustomerCohortsResponse>("/api/v1/customers/cohorts", {
      start_date: startDate,
      end_date: endDate,
      max_periods: maxPeriods,
    }),

  getCustomerRetention: (
    startDate?: string,
    endDate?: string,
    inactiveThresholdDays = 180,
    limit = 20
  ) =>
    fetchJson<CustomerRetentionResponse>("/api/v1/customers/retention", {
      start_date: startDate,
      end_date: endDate,
      inactive_threshold_days: inactiveThresholdDays,
      limit,
    }),

  getForecastModels: () => fetchJson<ForecastModelsResponse>("/api/v1/forecasts/models"),

  getForecastEvaluation: () =>
    fetchJson<ForecastEvaluationResponse>("/api/v1/forecasts/evaluation"),

  getTargetForecast: (
    targetId: string,
    modelName: "PatchTST" | "XGBoost" = "PatchTST",
    horizonDays = 28,
    lookbackDays = 90
  ) =>
    fetchJson<TargetForecastResponse>(`/api/v1/forecasts/${encodeURIComponent(targetId)}`, {
      model_name: modelName,
      horizon_days: horizonDays,
      lookback_days: lookbackDays,
    }),

  getInventoryOverview: () =>
    fetchJson<{ analytical_layer: string; overview: InventoryOverviewMetrics }>(
      "/api/v1/inventory/overview"
    ),

  getInventoryRisks: (
    stockoutRisk?: string,
    overstockRisk?: string,
    category?: string,
    limit = 50
  ) =>
    fetchJson<PaginatedResponse<InventorySkuRiskRow>>("/api/v1/inventory/risks", {
      stockout_risk: stockoutRisk,
      overstock_risk: overstockRisk,
      category,
      limit,
    }),

  getInventoryProductDetail: (productId: string) =>
    fetchJson<{ analytical_layer: string; item: InventoryRecommendationDetail }>(
      `/api/v1/inventory/${encodeURIComponent(productId)}`
    ),

  getSuppliersPerformance: (
    startDate?: string,
    endDate?: string,
    minDeliveredOrders = 20,
    riskTier?: string,
    limit = 50
  ) =>
    fetchJson<PaginatedResponse<SupplierPerformanceRow>>("/api/v1/suppliers/performance", {
      start_date: startDate,
      end_date: endDate,
      min_delivered_orders: minDeliveredOrders,
      risk_tier: riskTier,
      limit,
    }),

  getSupplyChainRisks: (
    startDate?: string,
    endDate?: string,
    minDeliveredOrders = 20,
    limit = 15
  ) =>
    fetchJson<SupplyChainRisksResponse>("/api/v1/supply-chain/risks", {
      start_date: startDate,
      end_date: endDate,
      min_delivered_orders: minDeliveredOrders,
      limit,
    }),

  getAnomaliesSummary: () =>
    fetchJson<{ analytical_layer: string; summary: AnomalySummaryPayload }>(
      "/api/v1/anomalies/summary"
    ),

  getAnomalies: (
    domain: "all" | "demand" | "orders" | "inventory" = "all",
    severity?: string,
    limit = 100
  ) =>
    fetchJson<PaginatedResponse<AnomalyRecord>>("/api/v1/anomalies", {
      domain,
      severity,
      limit,
    }),
    
  getMonitoringStatus: () =>
    fetchJson<MonitoringStatusResponse>("/api/v1/monitoring/status"),
};