import { useEffect, useState } from "react";
import { apiClient } from "../api/client";
import type {
  CategoryPerformanceRow,
  ProductRankingRow,
  RegionalSalesRow,
  SalesOverview,
  SalesTrendPoint,
  SeasonalityResponse,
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

export function SalesAnalytics() {
  const [startDate, setStartDate] = useState("2017-01-01");
  const [endDate, setEndDate] = useState("2018-08-31");
  const [granularity, setGranularity] = useState<"day" | "week" | "month">("month");
  const [selectedCategory, setSelectedCategory] = useState<string>("");

  const [overview, setOverview] = useState<SalesOverview | null>(null);
  const [trends, setTrends] = useState<SalesTrendPoint[]>([]);
  const [seasonality, setSeasonality] = useState<SeasonalityResponse | null>(null);
  const [categories, setCategories] = useState<CategoryPerformanceRow[]>([]);
  const [products, setProducts] = useState<ProductRankingRow[]>([]);
  const [regions, setRegions] = useState<RegionalSalesRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = async () => {
    setLoading(true);
    setError(null);
    try {
      const [ov, tr, seas, cats, prods, regs] = await Promise.all([
        apiClient.getSalesOverview(startDate, endDate),
        apiClient.getSalesTrends(granularity, startDate, endDate),
        apiClient.getSalesSeasonality(startDate, endDate),
        apiClient.getSalesCategories(startDate, endDate, 20, 0),
        apiClient.getSalesProducts(startDate, endDate, selectedCategory || undefined, 15, 0),
        apiClient.getSalesRegions(startDate, endDate, 15),
      ]);
      setOverview(ov);
      setTrends(tr.points);
      setSeasonality(seas);
      setCategories(cats.items);
      setProducts(prods.items);
      setRegions(regs.items);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load sales analytics");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadData();
  }, [startDate, endDate, granularity, selectedCategory]);

  return (
    <div>
      <SectionHeader
        title="Sales Analytics"
        subtitle="SQL-backed revenue trends, seasonality, Pareto category/product ranking, and regional fulfillment breakdown."
        badges={
          <>
            <LayerBadge layer="observed" />
            <ProvenanceBadge provenance="observed_real" />
          </>
        }
      />

      <div className="filter-bar">
        <div className="filter-group">
          <label htmlFor="sales-start">Start Date</label>
          <input
            id="sales-start"
            type="date"
            value={startDate}
            onChange={(e) => setStartDate(e.target.value)}
          />
        </div>
        <div className="filter-group">
          <label htmlFor="sales-end">End Date</label>
          <input
            id="sales-end"
            type="date"
            value={endDate}
            onChange={(e) => setEndDate(e.target.value)}
          />
        </div>
        <div className="filter-group">
          <label htmlFor="sales-gran">Granularity</label>
          <select
            id="sales-gran"
            value={granularity}
            onChange={(e) => setGranularity(e.target.value as "day" | "week" | "month")}
          >
            <option value="day">Daily</option>
            <option value="week">Weekly</option>
            <option value="month">Monthly</option>
          </select>
        </div>
        <div className="filter-group">
          <label htmlFor="sales-cat">Product Category Filter</label>
          <select
            id="sales-cat"
            value={selectedCategory}
            onChange={(e) => setSelectedCategory(e.target.value)}
          >
            <option value="">All Categories</option>
            {categories.map((c) => (
              <option key={c.category} value={c.category}>
                {c.category}
              </option>
            ))}
          </select>
        </div>
      </div>

      {loading && <LoadingState message="Querying PostgreSQL sales analytics..." />}
      {error && <ErrorState message={error} onRetry={() => void loadData()} />}

      {!loading && !error && overview && (
        <>
          <div className="kpi-grid">
            <KpiCard label="Net Revenue" value={formatCurrency(overview.net_revenue)} />
            <KpiCard label="Gross Order Value (GMV)" value={formatCurrency(overview.gmv)} />
            <KpiCard label="Valid Orders" value={formatNumber(overview.order_count)} />
            <KpiCard label="Units Sold" value={formatNumber(overview.unit_volume)} />
            <KpiCard label="Average Order Value" value={formatCurrency(overview.aov)} />
            <KpiCard
              label="Active SKUs"
              value={formatNumber(overview.active_products)}
              subtext={`Avg Items/Order: ${overview.avg_items_per_order.toFixed(2)}`}
            />
          </div>

          <div className="card">
            <div className="card-header">
              <h3>Revenue Trend ({granularity})</h3>
            </div>
            <PlotlyChart
              data={[
                {
                  x: trends.map((p) => p.period_start),
                  y: trends.map((p) => p.net_revenue),
                  type: "scatter",
                  mode: "lines+markers",
                  name: "Net Revenue",
                  line: { color: "#2563eb", width: 2.5 },
                },
                {
                  x: trends.map((p) => p.period_start),
                  y: trends.map((p) => p.gmv),
                  type: "scatter",
                  mode: "lines",
                  name: "GMV (incl. Freight)",
                  line: { color: "#94a3b8", width: 1.5, dash: "dot" },
                },
              ]}
              layout={{ yaxis: { title: { text: "BRL" } } }}
            />
          </div>

          <div className="card-grid-2">
            <div className="card">
              <div className="card-header">
                <h3>Day-of-Week Seasonality (Avg Daily Revenue)</h3>
              </div>
              {seasonality && (
                <PlotlyChart
                  data={[
                    {
                      x: seasonality.day_of_week.map((d) => d.day_name ?? String(d.day_of_week)),
                      y: seasonality.day_of_week.map((d) => d.avg_daily_revenue),
                      type: "bar",
                      marker: { color: "#2563eb" },
                      name: "Avg Daily Revenue",
                    },
                  ]}
                  layout={{ yaxis: { title: { text: "Avg Daily BRL" } } }}
                />
              )}
            </div>

            <div className="card">
              <div className="card-header">
                <h3>Top 15 Brazilian States by Net Revenue</h3>
              </div>
              <PlotlyChart
                data={[
                  {
                    x: regions.map((r) => r.state),
                    y: regions.map((r) => r.net_revenue),
                    type: "bar",
                    marker: { color: "#0d9488" },
                    name: "Net Revenue",
                  },
                ]}
                layout={{ yaxis: { title: { text: "Net Revenue (BRL)" } } }}
              />
            </div>
          </div>

          <div className="card" style={{ marginTop: 20 }}>
            <div className="card-header">
              <h3>
                Top Products by Net Revenue
                {selectedCategory ? ` (${selectedCategory})` : ""}
              </h3>
            </div>
            <div className="table-wrapper">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Product ID</th>
                    <th>Category</th>
                    <th>Net Revenue</th>
                    <th>Orders</th>
                    <th>Units</th>
                    <th>Avg Price</th>
                    <th>Revenue Share</th>
                  </tr>
                </thead>
                <tbody>
                  {products.map((p) => (
                    <tr key={p.product_id}>
                      <td className="mono">{p.product_id}</td>
                      <td>{p.category}</td>
                      <td>{formatCurrency(p.net_revenue)}</td>
                      <td>{formatNumber(p.order_count)}</td>
                      <td>{formatNumber(p.unit_volume)}</td>
                      <td>{formatCurrency(p.avg_price)}</td>
                      <td>{p.revenue_share_pct.toFixed(3)}%</td>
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