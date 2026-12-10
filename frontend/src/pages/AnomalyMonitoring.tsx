import { useEffect, useState } from "react";
import { apiClient } from "../api/client";
import type { AnomalyRecord, AnomalySummaryPayload } from "../api/types";
import {
  ErrorState,
  formatNumber,
  KpiCard,
  LayerBadge,
  LoadingState,
  ProvenanceBadge,
  RiskBadge,
  SectionHeader,
} from "../components/CommonUI";
import { PlotlyChart } from "../components/PlotlyChart";

export function AnomalyMonitoring() {
  const [domain, setDomain] = useState<"all" | "demand" | "orders" | "inventory">("all");
  const [severity, setSeverity] = useState("");

  const [summary, setSummary] = useState<AnomalySummaryPayload | null>(null);
  const [items, setItems] = useState<AnomalyRecord[]>([]);
  const [totalCount, setTotalCount] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = async () => {
    setLoading(true);
    setError(null);
    try {
      const [sumRes, listRes] = await Promise.all([
        apiClient.getAnomaliesSummary(),
        apiClient.getAnomalies(domain, severity || undefined, 150),
      ]);
      setSummary(sumRes.summary);
      setItems(listRes.items);
      setTotalCount(listRes.pagination.total);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load anomalies");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadData();
  }, [domain, severity]);

  const domainsMeta: Array<{ key: "demand" | "orders" | "inventory"; label: string; color: string }> = [
    { key: "demand", label: "Demand Shifts", color: "#2563eb" },
    { key: "orders", label: "Order Patterns (IsoForest)", color: "#dc2626" },
    { key: "inventory", label: "Inventory Movements (Synthetic)", color: "#d97706" },
  ];

  return (
    <div>
      <SectionHeader
        title="Anomaly Monitoring"
        subtitle="Unsupervised investigation triggers across daily demand shifts, multivariate order patterns, and stock movements."
        badges={<LayerBadge layer="predicted" />}
      />

      {summary && (
        <div className="callout callout-warn">
          <strong>Governance Policy:</strong> {summary.governance_policy}
        </div>
      )}

      <div className="filter-bar">
        <div className="filter-group">
          <label htmlFor="anom-domain">Operational Domain</label>
          <select
            id="anom-domain"
            value={domain}
            onChange={(e) =>
              setDomain(e.target.value as "all" | "demand" | "orders" | "inventory")
            }
          >
            <option value="all">All Domains</option>
            <option value="demand">Demand Shifts (Real)</option>
            <option value="orders">Order Patterns — Isolation Forest (Real)</option>
            <option value="inventory">Inventory Movements (Synthetic)</option>
          </select>
        </div>
        <div className="filter-group">
          <label htmlFor="anom-severity">Severity</label>
          <select
            id="anom-severity"
            value={severity}
            onChange={(e) => setSeverity(e.target.value)}
          >
            <option value="">All Severities</option>
            <option value="HIGH">HIGH</option>
            <option value="MEDIUM">MEDIUM</option>
          </select>
        </div>
      </div>

      {loading && <LoadingState message="Loading anomaly investigation queue..." />}
      {error && <ErrorState message={error} onRetry={() => void loadData()} />}

      {!loading && !error && summary && (
        <>
          <div className="kpi-grid">
            <KpiCard
              label="Demand Shift Alerts"
              value={formatNumber(summary.demand_anomalies.total_alerts)}
              subtext={`High: ${summary.demand_anomalies.high_severity} | Calendar Events: ${summary.demand_anomalies.known_calendar_event_alerts}`}
            />
            <KpiCard
              label="Abnormal Order Alerts"
              value={formatNumber(summary.order_anomalies.total_alerts)}
              subtext={`Flag Rate: ${summary.order_anomalies.flag_rate_pct.toFixed(2)}% of ${formatNumber(summary.order_anomalies.evaluated_orders)}`}
            />
            <KpiCard
              label="Inventory Movement Alerts"
              value={formatNumber(summary.inventory_movement_anomalies.total_alerts)}
              subtext={`Depletions: ${summary.inventory_movement_anomalies.abrupt_depletions} | Jumps: ${summary.inventory_movement_anomalies.abrupt_replenishment_jumps}`}
            />
            <KpiCard
              label="Filtered Results Shown"
              value={`${formatNumber(items.length)} / ${formatNumber(totalCount)}`}
              subtext="Status: investigation_trigger"
            />
          </div>

          <div className="card">
            <div className="card-header">
              <h3>Anomaly Timeline (Severity Score Over Time)</h3>
            </div>
            <PlotlyChart
              data={domainsMeta.map(({ key, label, color }) => {
                const sub = items.filter((a) => a.domain === key);
                return {
                  x: sub.map((a) => a.event_date),
                  y: sub.map((a) => a.score),
                  text: sub.map((a) => `${a.entity_id} | ${a.anomaly_type}`),
                  type: "scatter" as const,
                  mode: "markers" as const,
                  name: label,
                  marker: { color, size: 8, opacity: 0.8 },
                };
              })}
              layout={{
                xaxis: { title: { text: "Event Date" } },
                yaxis: { title: { text: "Anomaly Score / |Z-Score|" } },
              }}
            />
          </div>

          <div className="card">
            <div className="card-header">
              <h3>Investigation Trigger Log</h3>
            </div>
            <div className="table-wrapper">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Date</th>
                    <th>Domain</th>
                    <th>Entity ID</th>
                    <th>Anomaly Type</th>
                    <th>Severity</th>
                    <th>Score</th>
                    <th>Provenance</th>
                    <th>Explanation</th>
                  </tr>
                </thead>
                <tbody>
                  {items.slice(0, 60).map((a, idx) => (
                    <tr key={`${a.domain}-${a.entity_id}-${a.event_date}-${idx}`}>
                      <td>{a.event_date}</td>
                      <td>{a.domain}</td>
                      <td className="mono">{a.entity_id}</td>
                      <td>{a.anomaly_type}</td>
                      <td>
                        <RiskBadge level={a.severity} />
                      </td>
                      <td>{a.score.toFixed(2)}</td>
                      <td>
                        <ProvenanceBadge provenance={a.data_provenance} />
                      </td>
                      <td className="wrap-cell">{a.explanation}</td>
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