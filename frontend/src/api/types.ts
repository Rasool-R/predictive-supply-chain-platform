export type AnalyticalLayer = "observed" | "predicted" | "recommendation";

export interface PaginationMeta {
  total: number;
  limit: number;
  offset: number;
  has_more: boolean;
}

export interface PaginatedResponse<T> {
  analytical_layer: AnalyticalLayer;
  data_provenance: string;
  pagination: PaginationMeta;
  items: T[];
}

export interface HealthResponse {
  status: "ok" | "degraded";
  environment: string;
  database: "ok" | "unavailable";
  artifacts: Record<string, boolean>;
}

export interface SalesOverview {
  analytical_layer?: "observed";
  data_provenance?: string;
  start_date: string | null;
  end_date: string | null;
  net_revenue: number;
  total_freight: number;
  gmv: number;
  order_count: number;
  unit_volume: number;
  unique_customers: number;
  active_products: number;
  aov: number;
  avg_items_per_order: number;
}

export interface SalesTrendPoint {
  period_start: string;
  net_revenue: number;
  gmv: number;
  order_count: number;
  unit_volume: number;
  aov: number;
  revenue_growth_pct: number | null;
  order_growth_pct: number | null;
}

export interface SalesTrendsResponse {
  analytical_layer: "observed";
  data_provenance: string;
  granularity: "day" | "week" | "month";
  start_date: string | null;
  end_date: string | null;
  points: SalesTrendPoint[];
}

export interface SeasonalityRow {
  day_of_week?: number;
  day_name?: string;
  month?: number;
  is_holiday?: boolean;
  avg_daily_revenue: number;
  avg_daily_orders: number;
  avg_daily_units: number;
  days_observed: number;
}

export interface SeasonalityResponse {
  analytical_layer: "observed";
  data_provenance: string;
  day_of_week: SeasonalityRow[];
  month_of_year: SeasonalityRow[];
  holiday_vs_regular: SeasonalityRow[];
}

export interface CategoryPerformanceRow {
  category: string;
  net_revenue: number;
  order_count: number;
  unit_volume: number;
  product_count: number;
  avg_unit_price: number;
  revenue_share_pct: number;
  cumulative_share_pct: number;
  half_period_growth_pct: number | null;
}

export interface ProductRankingRow {
  product_id: string;
  category: string;
  net_revenue: number;
  order_count: number;
  unit_volume: number;
  avg_price: number;
  revenue_share_pct: number;
}

export interface RegionalSalesRow {
  state: string;
  net_revenue: number;
  total_freight: number;
  order_count: number;
  unit_volume: number;
  unique_customers: number;
  aov: number;
  avg_lead_time_days: number | null;
  otd_rate_pct: number | null;
  revenue_share_pct: number;
  cumulative_share_pct: number;
}

export interface CustomerMetrics {
  analytical_layer?: "observed";
  data_provenance?: string;
  total_unique_customers: number;
  repeat_customers: number;
  repeat_rate_pct: number;
  avg_frequency: number;
  is_predictive_clv_supported: boolean;
  rationale: string;
}

export interface RFMSegmentRow {
  rfm_segment: string;
  customer_count: number;
  customer_share_pct: number;
  total_revenue: number;
  revenue_share_pct: number;
  avg_recency_days: number;
  avg_frequency: number;
  avg_monetary: number;
  avg_order_value: number;
}

export interface ClusterBenchmarkRow {
  algorithm: string;
  params: string;
  n_clusters: number;
  noise_pct: number;
  silhouette_score: number | null;
  davies_bouldin_index: number | null;
  stability_ari: number | null;
}

export interface ClusterProfileRow {
  cluster_id: number;
  cluster_label: string;
  customer_count: number;
  customer_share_pct: number;
  total_revenue: number;
  revenue_share_pct: number;
  avg_recency_days: number;
  avg_frequency: number;
  avg_monetary: number;
  avg_categories: number;
}

export interface CustomerSegmentsResponse {
  analytical_layer: "observed";
  data_provenance: string;
  rfm_segments: RFMSegmentRow[];
  clustering_selected_k: number | null;
  clustering_benchmarks: ClusterBenchmarkRow[] | null;
  cluster_profiles: ClusterProfileRow[] | null;
}

export interface CohortRecord {
  cohort_month: string;
  period_index: number;
  cohort_size: number;
  active_customers: number;
  retention_rate_pct: number;
}

export interface CustomerCohortsResponse {
  analytical_layer: "observed";
  data_provenance: string;
  max_periods: number;
  records: CohortRecord[];
}

export interface AtRiskCustomerRow {
  customer_unique_id: string;
  state: string;
  recency_days: number;
  frequency: number;
  monetary: number;
  avg_order_value: number;
  rfm_segment: string;
}

export interface CustomerRetentionResponse {
  analytical_layer: "observed";
  data_provenance: string;
  repeat_rate_pct: number;
  inactive_threshold_days: number;
  at_risk_customers: AtRiskCustomerRow[];
}

export interface ForecastModelSummary {
  model_name: string;
  has_forward_artifact: boolean;
  category_wape_pct: number | null;
  category_mae: number | null;
  category_bias_pct: number | null;
}

export interface ForecastModelsResponse {
  analytical_layer: "predicted";
  models: ForecastModelSummary[];
  available_series: string[];
}

export interface BenchmarkRow {
  model_name: string;
  mae: number;
  rmse: number;
  wape_pct: number;
  mase: number;
  bias_pct: number;
  picp_90_pct: number | null;
}

export interface HorizonBreakdownRow {
  model_name: string;
  horizon_bucket: string;
  mae: number;
  rmse: number;
  wape_pct: number;
  bias_pct: number;
}

export interface ForecastEvaluationResponse {
  analytical_layer: "predicted";
  data_provenance: string;
  category_benchmark: BenchmarkRow[];
  marketplace_benchmark: BenchmarkRow[];
  horizon_breakdown: HorizonBreakdownRow[];
}

export interface TargetForecastResponse {
  analytical_layer: "predicted";
  target_id: string;
  target_type: "marketplace" | "category" | "product";
  resolved_series_id: string;
  model_name: string;
  scale_factor: number;
  historical: Array<{ date: string; actual_demand: number }>;
  forecast: Array<{
    date: string;
    horizon_step: number;
    y_pred: number;
    lower_90: number;
    upper_90: number;
  }>;
}

export interface InventoryOverviewMetrics {
  evaluation_date: string;
  tracked_skus: number;
  total_on_hand_units: number;
  total_incoming_units: number;
  avg_days_of_supply: number;
  avg_dio_days: number;
  avg_annualized_turnover: number;
  avg_stockout_rate_30d_pct: number;
  high_stockout_risk_skus: number;
  medium_stockout_risk_skus: number;
  high_overstock_risk_skus: number;
  reorder_recommendations: number;
  reduce_order_recommendations: number;
  hold_recommendations: number;
  total_recommended_reorder_units: number;
  inventory_data_provenance: string;
  supplier_data_provenance: string;
}

export interface InventorySkuRiskRow {
  product_id: string;
  category: string;
  seller_id: string;
  on_hand_qty: number;
  incoming_qty: number;
  inventory_position: number;
  expected_daily_demand: number;
  avg_lead_time_days: number;
  safety_stock: number;
  reorder_point: number;
  days_of_supply: number | null;
  dio_days: number | null;
  annualized_turnover: number | null;
  stockout_rate_30d_pct: number;
  stockout_risk: "HIGH" | "MEDIUM" | "LOW";
  overstock_risk: "HIGH" | "MEDIUM" | "LOW";
  recommended_action: "REORDER" | "HOLD" | "REDUCE_ORDER";
  recommended_order_qty: number;
  data_provenance: string;
}

export interface InventoryRecommendationDetail {
  product_id: string;
  category: string;
  evaluation_date: string;
  data_provenance: string;
  inventory_position: {
    on_hand_qty: number;
    incoming_qty: number;
    reserved_qty: number;
    net_inventory_position: number;
  };
  forecast_summary: {
    model_name: string;
    expected_daily_demand: number;
    demand_std_daily: number;
    expected_lead_time_consumption: number;
    horizon_days: number;
  };
  lead_time_summary: {
    avg_lead_time_days: number;
    lead_time_std_days: number;
    target_service_level: number;
  };
  computed_thresholds: {
    safety_stock: number;
    reorder_point: number;
    days_of_supply: number | null;
    dio_days: number | null;
    annualized_turnover: number | null;
    stockout_rate_30d_pct: number;
  };
  risk_classification: {
    stockout_risk: string;
    overstock_risk: string;
  };
  recommended_action: string;
  recommended_order_qty: number;
  explanation: string;
}

export interface SupplierPerformanceRow {
  seller_id: string;
  seller_state: string;
  delivered_orders: number;
  units_fulfilled: number;
  net_revenue: number;
  avg_lead_time_days: number;
  median_lead_time_days: number;
  std_lead_time_days: number;
  otd_rate_pct: number;
  avg_late_delay_days: number;
  late_orders: number;
  late_rate_pct: number;
  risk_tier: "HIGH" | "MEDIUM" | "LOW";
  risk_score: number;
  data_provenance: string;
}

export interface SupplyChainSummary {
  evaluated_suppliers: number;
  total_delivered_orders: number;
  weighted_otd_rate_pct: number;
  avg_lead_time_days: number;
  avg_lead_time_std_days: number;
  high_risk_suppliers: number;
  medium_risk_suppliers: number;
  low_risk_suppliers: number;
  data_provenance: string;
}

export interface SupplyChainRisksResponse {
  analytical_layer: "observed";
  data_provenance: string;
  summary: SupplyChainSummary;
  high_risk_suppliers: SupplierPerformanceRow[];
}

export interface AnomalySummaryPayload {
  governance_policy: string;
  demand_anomalies: {
    total_alerts: number;
    high_severity: number;
    known_calendar_event_alerts: number;
    data_provenance: string;
  };
  order_anomalies: {
    evaluated_orders: number;
    total_alerts: number;
    flag_rate_pct: number;
    chronology_anomaly_overlap: number;
    data_provenance: string;
  };
  inventory_movement_anomalies: {
    total_alerts: number;
    abrupt_depletions: number;
    abrupt_replenishment_jumps: number;
    data_provenance: string;
  };
}

export interface AnomalyRecord {
  domain: "demand" | "orders" | "inventory";
  event_date: string;
  entity_id: string;
  anomaly_type: string;
  severity: "HIGH" | "MEDIUM" | "LOW";
  score: number;
  status: string;
  detection_method: string;
  data_provenance: string;
  explanation: string;
  details: Record<string, unknown>;
}

export interface ExecutiveOverviewResponse {
  sales: SalesOverview;
  customers: CustomerMetrics;
  supply_chain: SupplyChainSummary;
  inventory: InventoryOverviewMetrics;
  anomalies: AnomalySummaryPayload;
}

export interface ModelRegistryInfo {
  registered_model_name: string;
  version: string;
  alias: string;
  model_uri: string;
  source_run_id: string;
  model_name: string;
  model_family: string;
  category_wape_pct: number;
  dataset_sha256: string;
}

export interface SeriesDriftRow {
  series_id: string;
  reference_mean: number;
  recent_mean: number;
  mean_shift_pct: number;
  psi: number;
  drift_level: "HIGH" | "MODERATE" | "LOW";
}

export interface MonitoringStatusResponse {
  analytical_layer: "predicted";
  generated_at_utc: string;
  overall_status: "PASS" | "WARN" | "FAIL";
  dataset_fingerprint: {
    rows: number;
    series_count: number;
    min_date: string | null;
    max_date: string | null;
    sha256_prefix: string;
  };
  data_quality: {
    status: "PASS" | "WARN" | "FAIL";
    total_rows: number;
    duplicate_keys: number;
    negative_demand_rows: number;
    missing_date_gaps: number;
    max_missing_feature_rate_pct: number;
  };
  data_drift: {
    status: "PASS" | "WARN";
    reference_window: string;
    recent_window: string;
    high_drift_series_count: number;
    moderate_drift_series_count: number;
    series_drift: SeriesDriftRow[];
  };
  forecast_degradation: {
    status: "PASS" | "WARN";
    wape_degradation_threshold_pct: number;
  };
  latency_benchmarks: Record<
    string,
    { runs: number; mean_ms: number; p95_ms: number; max_ms: number }
  >;
  mlflow_runs: Record<string, string>;
  model_registry: ModelRegistryInfo | null;
}
