import { useEffect, useState } from "react";
import { apiClient } from "../api/client";
import type { SupplierPerformanceRow, SupplyChainRisksResponse } from "../api/types";
import {
  ErrorState,
  formatCurrency,
  formatNumber,
  KpiCard,
  LayerBadge,
  LoadingState,
  ProvenanceBadge,
  RiskBadge,
  SectionHeader,
} from "../components/CommonUI";
import { PlotlyChart } from "../components/PlotlyChart";

export function SupplyChainAnalytics() {
  const [startDate, setStartDate] = useState("2017-01-01");
  const [endDate, setEndDate] = useState("2018-08-31");
  const [minOrders, setMinOrders] = useState(20);
  const [riskTier, setRiskTier] = useState("");

  const [risksData, setRisksData] = useState<SupplyChainRisksResponse | null>(null);
  const [suppliers, setSuppliers] = useState<SupplierPerformanceRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = async () => {
    setLoading(true);
    setError(null);
    try {
      const [scRisks, supRes] = await Promise.all([
        apiClient.getSupplyChainRisks(startDate, endDate, minOrders, 15),
        apiClient.getSuppliersPerformance(
          startDate,
          endDate,
          minOrders,
          riskTier || undefined,
          100
        ),
      ]);
      setRisksData(scRisks);
      setSuppliers(supRes.items);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load supply chain analytics");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadData();
  }, [startDate, endDate, minOrders, riskTier]);

  const tiers: Array<{ key: "HIGH" | "MEDIUM" | "LOW"; color: string }> = [
    { key: "HIGH", color: "#dc2626" },
    { key: "MEDIUM", color: "#d97706" },
    { key: "LOW", color: "#16a34a" },
  ];

  return (
    <div>
      <SectionHeader
        title="Supply Chain Analytics"
        subtitle="Observed seller delivery reliability, On-Time Delivery (OTD) rates, lead-time variability, and supplier risk scoring."
        badges={
          <>
            <LayerBadge layer="observed" />
            <ProvenanceBadge provenance="observed_real" />
          </>
        }
      />

      <div className="filter-bar">
        <div className="filter-group">
          <label htmlFor="sc-start">Start Date</label>
          <input
            id="sc-start"
            type="date"
            value={startDate}
            onChange={(e) => setStartDate(e.target.value)}
          />
        </div>
        <div className="filter-group">
          <label htmlFor="sc-end">End Date</label>
          <input
            id="sc-end"
            type="date"
            value={endDate}
            onChange={(e) => setEndDate(e.target.value)}
          />
        </div>
        <div className="filter-group">
          <label htmlFor="sc-min-orders">Min Delivered Orders</label>
          <select
            id="sc-min-orders"
            value={minOrders}
            onChange={(e) => setMinOrders(Number(e.target.value))}
          >
            <option value={10}>&gt;= 10 orders</option>
            <option value={20}>&gt;= 20 orders</option>
            <option value={50}>&gt;= 50 orders</option>
            <option value={100}>&gt;= 100 orders</option>
          </select>
        </div>
        <div className="filter-group">
          <label htmlFor="sc-tier">Risk Tier</label>
          <select
            id="sc-tier"
            value={riskTier}
            onChange={(e) => setRiskTier(e.target.value)}
          >
            <option value="">All Tiers</option>
            <option value="HIGH">HIGH</option>
            <option value="MEDIUM">MEDIUM</option>
            <option value="LOW">LOW</option>
          </select>
        </div>
      </div>

      {loading && <LoadingState message="Evaluating observed supplier performance..." />}
      {error && <ErrorState message={error} onRetry={() => void loadData()} />}

      {!loading && !error && risksData && (
        <>
          <div className="kpi-grid">
            <KpiCard
              label="Evaluated Suppliers"
              value={formatNumber(risksData.summary.evaluated_suppliers)}
              subtext={`Orders Covered: ${formatNumber(risksData.summary.total_delivered_orders)}`}
            />
            <KpiCard
              label="Weighted OTD Rate"
              value={`${risksData.summary.weighted_otd_rate_pct.toFixed(2)}%`}
              subtext="Delivered <= Estimated Date"
            />
            <KpiCard
              label="Avg Lead Time"
              value={`${risksData.summary.avg_lead_time_days.toFixed(2)} days`}
              subtext={`Std Dev: ${risksData.summary.avg_lead_time_std_days.toFixed(2)} days`}
            />
            <KpiCard
              label="High-Risk Suppliers"
              value={formatNumber(risksData.summary.high_risk_suppliers)}
              subtext={`Medium: ${risksData.summary.medium_risk_suppliers} | Low: ${risksData.summary.low_risk_suppliers}`}
            />
          </div>

          <div className="card-grid-2">
            <div className="card">
              <div className="card-header">
                <h3>Supplier Lead Time vs. On-Time Delivery Rate</h3>
              </div>
              <PlotlyChart
                data={tiers.map(({ key, color }) => {
                  const sub = suppliers.filter((s) => s.risk_tier === key);
                  return {
                    x: sub.map((s) => s.avg_lead_time_days),
                    y: sub.map((s) => s.otd_rate_pct),
                    text: sub.map(
                      (s) =>
                        `Seller ${s.seller_id.slice(0, 8)} (${s.seller_state}) | Orders: ${s.delivered_orders}`
                    ),
                    type: "scatter" as const,
                    mode: "markers" as const,
                    name: `${key} Risk`,
                    marker: { color, size: 9, opacity: 0.78 },
                  };
                })}
                layout={{
                  xaxis: { title: { text: "Avg Delivery Lead Time (Days)" } },
                  yaxis: { title: { text: "On-Time Delivery Rate (%)" } },
                }}
              />
            </div>

            <div className="card">
              <div className="card-header">
                <h3>Supplier Risk Tier Distribution</h3>
              </div>
              <PlotlyChart
                data={[
                  {
                    x: ["HIGH", "MEDIUM", "LOW"],
                    y: [
                      risksData.summary.high_risk_suppliers,
                      risksData.summary.medium_risk_suppliers,
                      risksData.summary.low_risk_suppliers,
                    ],
                    type: "bar",
                    marker: { color: ["#dc2626", "#d97706", "#16a34a"] },
                  },
                ]}
                layout={{ yaxis: { title: { text: "Supplier Count" } } }}
              />
            </div>
          </div>

          <div className="card" style={{ marginTop: 20 }}>
            <div className="card-header">
              <h3>Supplier Performance & Delivery Delay Table</h3>
            </div>
            <div className="table-wrapper">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Seller ID</th>
                    <th>State</th>
                    <th>Delivered Orders</th>
                    <th>Net Revenue</th>
                    <th>Avg Lead Time</th>
                    <th>Lead Time Std</th>
                    <th>OTD Rate</th>
                    <th>Avg Delay (Late)</th>
                    <th>Risk Score</th>
                    <th>Risk Tier</th>
                  </tr>
                </thead>
                <tbody>
                  {suppliers.slice(0, 40).map((s) => (
                    <tr key={s.seller_id}>
                      <td className="mono">{s.seller_id}</td>
                      <td>{s.seller_state}</td>
                      <td>{formatNumber(s.delivered_orders)}</td>
                      <td>{formatCurrency(s.net_revenue)}</td>
                      <td>{s.avg_lead_time_days.toFixed(2)}d</td>
                      <td>{s.std_lead_time_days.toFixed(2)}d</td>
                      <td>{s.otd_rate_pct.toFixed(2)}%</td>
                      <td>{s.avg_late_delay_days.toFixed(2)}d</td>
                      <td>{s.risk_score.toFixed(1)}</td>
                      <td>
                        <RiskBadge level={s.risk_tier} />
                      </td>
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