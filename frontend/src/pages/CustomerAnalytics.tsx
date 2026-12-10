import { useEffect, useState } from "react";
import { apiClient } from "../api/client";
import type {
  CustomerCohortsResponse,
  CustomerMetrics,
  CustomerRetentionResponse,
  CustomerSegmentsResponse,
} from "../api/types";
import {
  ErrorState,
  formatCurrency,
  formatNumber,
  KpiCard,
  LayerBadge,
  LoadingState,
  ProvenanceBadge,
  SectionHeader,
} from "../components/CommonUI";
import { PlotlyChart } from "../components/PlotlyChart";

export function CustomerAnalytics() {
  const [startDate, setStartDate] = useState("2017-01-01");
  const [endDate, setEndDate] = useState("2018-08-31");
  const [includeClustering, setIncludeClustering] = useState(false);

  const [metrics, setMetrics] = useState<CustomerMetrics | null>(null);
  const [segments, setSegments] = useState<CustomerSegmentsResponse | null>(null);
  const [cohorts, setCohorts] = useState<CustomerCohortsResponse | null>(null);
  const [retention, setRetention] = useState<CustomerRetentionResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = async () => {
    setLoading(true);
    setError(null);
    try {
      const [m, seg, coh, ret] = await Promise.all([
        apiClient.getCustomerMetrics(startDate, endDate),
        apiClient.getCustomerSegments(startDate, endDate, includeClustering),
        apiClient.getCustomerCohorts(startDate, endDate, 8),
        apiClient.getCustomerRetention(startDate, endDate, 180, 12),
      ]);
      setMetrics(m);
      setSegments(seg);
      setCohorts(coh);
      setRetention(ret);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load customer analytics");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadData();
  }, [startDate, endDate, includeClustering]);

  // Build cohort retention heatmap matrix (months 1..8 so post-acquisition retention is readable)
  const cohortMonths = cohorts
    ? Array.from(new Set(cohorts.records.map((r) => r.cohort_month))).sort()
    : [];
  const periodIndices = [1, 2, 3, 4, 5, 6, 7, 8];
  const cohortLookup = new Map<string, number>();
  if (cohorts) {
    for (const r of cohorts.records) {
      cohortLookup.set(`${r.cohort_month}|${r.period_index}`, r.retention_rate_pct);
    }
  }
  const zMatrix = cohortMonths.map((cm) =>
    periodIndices.map((p) => cohortLookup.get(`${cm}|${p}`) ?? null)
  );

  return (
    <div>
      <SectionHeader
        title="Customer Analytics"
        subtitle="Observed RFM segmentation, unsupervised clustering benchmarks, monthly cohort retention, and at-risk repeat customers."
        badges={
          <>
            <LayerBadge layer="observed" />
            <ProvenanceBadge provenance="observed_real" />
          </>
        }
      />

      <div className="filter-bar">
        <div className="filter-group">
          <label htmlFor="cust-start">Start Date</label>
          <input
            id="cust-start"
            type="date"
            value={startDate}
            onChange={(e) => setStartDate(e.target.value)}
          />
        </div>
        <div className="filter-group">
          <label htmlFor="cust-end">End Date</label>
          <input
            id="cust-end"
            type="date"
            value={endDate}
            onChange={(e) => setEndDate(e.target.value)}
          />
        </div>
        <div className="filter-group">
          <label htmlFor="cust-cluster">Unsupervised Clustering</label>
          <button
            id="cust-cluster"
            type="button"
            className="btn-secondary"
            onClick={() => setIncludeClustering((prev) => !prev)}
          >
            {includeClustering ? "Hide Clustering Profiles" : "Load K-Means / Ward / DBSCAN"}
          </button>
        </div>
      </div>

      {loading && <LoadingState message="Computing observed customer analytics..." />}
      {error && <ErrorState message={error} onRetry={() => void loadData()} />}

      {!loading && !error && metrics && segments && retention && (
        <>
          <div className="kpi-grid">
            <KpiCard
              label="Unique Customers"
              value={formatNumber(metrics.total_unique_customers)}
            />
            <KpiCard
              label="Repeat Buyers (>= 2 Orders)"
              value={formatNumber(metrics.repeat_customers)}
              subtext={`Repeat Rate: ${metrics.repeat_rate_pct.toFixed(2)}%`}
            />
            <KpiCard
              label="Avg Order Frequency"
              value={metrics.avg_frequency.toFixed(3)}
            />
            <KpiCard
              label="Predictive CLV Supported"
              value={metrics.is_predictive_clv_supported ? "YES" : "NO"}
              subtext="Observed Monetary reported instead"
            />
          </div>

          <div className="callout callout-warn">
            <strong>CLV Data Guardrail:</strong> {metrics.rationale}
          </div>

          <div className="card-grid-2">
            <div className="card">
              <div className="card-header">
                <h3>RFM Segment Distribution (Revenue Share vs. Customer Share)</h3>
              </div>
              <PlotlyChart
                data={[
                  {
                    x: segments.rfm_segments.map((s) => s.rfm_segment),
                    y: segments.rfm_segments.map((s) => s.revenue_share_pct),
                    type: "bar",
                    name: "Revenue Share (%)",
                    marker: { color: "#2563eb" },
                  },
                  {
                    x: segments.rfm_segments.map((s) => s.rfm_segment),
                    y: segments.rfm_segments.map((s) => s.customer_share_pct),
                    type: "bar",
                    name: "Customer Share (%)",
                    marker: { color: "#94a3b8" },
                  },
                ]}
                layout={{
                  barmode: "group",
                  yaxis: { title: { text: "Share (%)" } },
                  xaxis: { tickangle: -20 },
                  margin: { t: 28, r: 20, b: 90, l: 54 },
                }}
              />
            </div>

            <div className="card">
              <div className="card-header">
                <h3>Cohort Retention Heatmap (Months +1 to +8, %)</h3>
              </div>
              <PlotlyChart
                data={[
                  {
                    z: zMatrix,
                    x: periodIndices.map((p) => `M+${p}`),
                    y: cohortMonths,
                    type: "heatmap",
                    colorscale: "Blues",
                    hoverongaps: false,
                  },
                ]}
                layout={{
                  xaxis: { title: { text: "Months Since Acquisition" } },
                  yaxis: { autorange: "reversed" },
                  margin: { t: 20, r: 20, b: 48, l: 96 },
                }}
              />
            </div>
          </div>

          {includeClustering && segments.cluster_profiles && (
            <div className="card" style={{ marginTop: 20 }}>
              <div className="card-header">
                <h3>K-Means Customer Cluster Profiles (k = {segments.clustering_selected_k})</h3>
              </div>
              <div className="table-wrapper">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Cluster</th>
                      <th>Customers</th>
                      <th>Customer Share</th>
                      <th>Total Revenue</th>
                      <th>Revenue Share</th>
                      <th>Avg Recency (d)</th>
                      <th>Avg Frequency</th>
                      <th>Avg Monetary</th>
                    </tr>
                  </thead>
                  <tbody>
                    {segments.cluster_profiles.map((c) => (
                      <tr key={c.cluster_id}>
                        <td>{c.cluster_label}</td>
                        <td>{formatNumber(c.customer_count)}</td>
                        <td>{c.customer_share_pct.toFixed(2)}%</td>
                        <td>{formatCurrency(c.total_revenue)}</td>
                        <td>{c.revenue_share_pct.toFixed(2)}%</td>
                        <td>{c.avg_recency_days.toFixed(1)}</td>
                        <td>{c.avg_frequency.toFixed(2)}</td>
                        <td>{formatCurrency(c.avg_monetary)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          <div className="card" style={{ marginTop: 20 }}>
            <div className="card-header">
              <h3>
                High-Value At-Risk Repeat Customers (Recency &gt;= {retention.inactive_threshold_days}{" "}
                Days)
              </h3>
            </div>
            <div className="table-wrapper">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Customer Unique ID</th>
                    <th>State</th>
                    <th>Recency (Days)</th>
                    <th>Orders</th>
                    <th>Observed Spend</th>
                    <th>AOV</th>
                    <th>RFM Segment</th>
                  </tr>
                </thead>
                <tbody>
                  {retention.at_risk_customers.map((c) => (
                    <tr key={c.customer_unique_id}>
                      <td className="mono">{c.customer_unique_id}</td>
                      <td>{c.state}</td>
                      <td>{c.recency_days.toFixed(1)}</td>
                      <td>{c.frequency}</td>
                      <td>{formatCurrency(c.monetary)}</td>
                      <td>{formatCurrency(c.avg_order_value)}</td>
                      <td>{c.rfm_segment}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </div>
  );
}