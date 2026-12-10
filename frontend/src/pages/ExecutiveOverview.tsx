import { useEffect, useState } from "react";
import { apiClient } from "../api/client";
import type {
  CategoryPerformanceRow,
  ExecutiveOverviewResponse,
  SalesTrendPoint,
} from "../api/types";
import {
  ErrorState,
  formatCurrency,
  formatNumber,
  KpiCard,
  LayerBadge,
  LoadingState,
  SectionHeader,
} from "../components/CommonUI";
import { PlotlyChart } from "../components/PlotlyChart";

export function ExecutiveOverview() {
  const [overview, setOverview] = useState<ExecutiveOverviewResponse | null>(null);
  const [trends, setTrends] = useState<SalesTrendPoint[]>([]);
  const [categories, setCategories] = useState<CategoryPerformanceRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = async () => {
    setLoading(true);
    setError(null);
    try {
      const [ov, tr, cats] = await Promise.all([
        apiClient.getExecutiveOverview(),
        apiClient.getSalesTrends("month"),
        apiClient.getSalesCategories(undefined, undefined, 8, 0),
      ]);
      setOverview(ov);
      setTrends(tr.points);
      setCategories(cats.items);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load executive overview");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadData();
  }, []);

  if (loading) return <LoadingState message="Loading executive overview..." />;
  if (error || !overview) {
    return <ErrorState message={error ?? "No overview data"} onRetry={() => void loadData()} />;
  }

  const totalAlerts =
    overview.anomalies.demand_anomalies.total_alerts +
    overview.anomalies.order_anomalies.total_alerts +
    overview.anomalies.inventory_movement_anomalies.total_alerts;

  return (
    <div>
      <SectionHeader
        title="Executive Overview"
        subtitle="Cross-domain summary separating verified historical metrics, predictive risk signals, and explainable inventory actions."
        badges={
          <>
            <LayerBadge layer="observed" />
            <LayerBadge layer="predicted" />
            <LayerBadge layer="recommendation" />
          </>
        }
      />

      <div className="kpi-grid">
        <KpiCard
          label="Net Revenue (Observed)"
          value={formatCurrency(overview.sales.net_revenue)}
          subtext={`GMV: ${formatCurrency(overview.sales.gmv)}`}
        />
        <KpiCard
          label="Valid Orders"
          value={formatNumber(overview.sales.order_count)}
          subtext={`AOV: ${formatCurrency(overview.sales.aov)}`}
        />
        <KpiCard
          label="Unique Customers"
          value={formatNumber(overview.customers.total_unique_customers)}
          subtext={`Repeat Rate: ${overview.customers.repeat_rate_pct.toFixed(2)}%`}
        />
        <KpiCard
          label="Supplier OTD Rate (Real)"
          value={`${overview.supply_chain.weighted_otd_rate_pct.toFixed(2)}%`}
          subtext={`Avg Lead Time: ${overview.supply_chain.avg_lead_time_days.toFixed(1)}d`}
        />
        <KpiCard
          label="SKUs Needing Reorder"
          value={formatNumber(overview.inventory.reorder_recommendations)}
          subtext={`High Stockout Risk: ${overview.inventory.high_stockout_risk_skus} (Synthetic Stock)`}
        />
        <KpiCard
          label="Investigation Triggers"
          value={formatNumber(totalAlerts)}
          subtext={`Demand: ${overview.anomalies.demand_anomalies.total_alerts} | Orders: ${overview.anomalies.order_anomalies.total_alerts}`}
        />
      </div>

      <div className="callout">
        <strong>Governance Separation:</strong> Sales, customer repeat rate, and supplier delivery
        metrics reflect observed Olist transactions. Inventory stockout/reorder counts combine real
        forecasts and real supplier lead times with the isolated synthetic warehouse layer.
      </div>

      <div className="card-grid-2">
        <div className="card">
          <div className="card-header">
            <h3>Monthly Net Revenue & Order Volume</h3>
            <LayerBadge layer="observed" />
          </div>
          <PlotlyChart
            data={[
              {
                x: trends.map((p) => p.period_start),
                y: trends.map((p) => p.net_revenue),
                type: "scatter",
                mode: "lines+markers",
                name: "Net Revenue (BRL)",
                line: { color: "#2563eb", width: 2.5 },
              },
              {
                x: trends.map((p) => p.period_start),
                y: trends.map((p) => p.order_count),
                type: "bar",
                name: "Orders",
                yaxis: "y2",
                opacity: 0.25,
                marker: { color: "#0d9488" },
              },
            ]}
            layout={{
              yaxis: { title: { text: "Net Revenue (BRL)" } },
              yaxis2: {
                title: { text: "Orders" },
                overlaying: "y",
                side: "right",
                showgrid: false,
              },
              margin: { t: 28, r: 58, b: 48, l: 64 },
            }}
          />
        </div>

        <div className="card">
          <div className="card-header">
            <h3>Top 8 Categories by Net Revenue</h3>
            <LayerBadge layer="observed" />
          </div>
          <PlotlyChart
            data={[
              {
                y: [...categories].reverse().map((c) => c.category),
                x: [...categories].reverse().map((c) => c.net_revenue),
                type: "bar",
                orientation: "h",
                marker: { color: "#0d9488" },
                name: "Net Revenue",
              },
            ]}
            layout={{
              xaxis: { title: { text: "Net Revenue (BRL)" } },
              margin: { t: 20, r: 20, b: 46, l: 150 },
            }}
          />
        </div>
      </div>
    </div>
  );
}