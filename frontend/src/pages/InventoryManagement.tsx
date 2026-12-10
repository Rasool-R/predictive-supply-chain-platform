import { useEffect, useState } from "react";
import { apiClient } from "../api/client";
import type {
  InventoryOverviewMetrics,
  InventoryRecommendationDetail,
  InventorySkuRiskRow,
} from "../api/types";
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

export function InventoryManagement() {
  const [stockoutFilter, setStockoutFilter] = useState("");
  const [overstockFilter, setOverstockFilter] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("");
  const [availableCategories, setAvailableCategories] = useState<string[]>([]);

  const [overview, setOverview] = useState<InventoryOverviewMetrics | null>(null);
  const [skus, setSkus] = useState<InventorySkuRiskRow[]>([]);
  const [selectedDetail, setSelectedDetail] = useState<InventoryRecommendationDetail | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = async () => {
    setLoading(true);
    setError(null);
    try {
      const [ovRes, riskRes] = await Promise.all([
        apiClient.getInventoryOverview(),
        apiClient.getInventoryRisks(
          stockoutFilter || undefined,
          overstockFilter || undefined,
          categoryFilter || undefined,
          100
        ),
      ]);
      setOverview(ovRes.overview);
      setSkus(riskRes.items);

      if (!categoryFilter && !stockoutFilter && !overstockFilter) {
        const cats = Array.from(new Set(riskRes.items.map((r) => r.category))).sort();
        setAvailableCategories(cats);
      }

      if (riskRes.items.length > 0 && !selectedDetail) {
        void loadDetail(riskRes.items[0].product_id);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load inventory metrics");
    } finally {
      setLoading(false);
    }
  };

  const loadDetail = async (productId: string) => {
    setDetailLoading(true);
    try {
      const res = await apiClient.getInventoryProductDetail(productId);
      setSelectedDetail(res.item);
    } catch {
      setSelectedDetail(null);
    } finally {
      setDetailLoading(false);
    }
  };

  useEffect(() => {
    void loadData();
  }, [stockoutFilter, overstockFilter, categoryFilter]);

  const topChartSkus = skus.slice(0, 12);

  return (
    <div>
      <SectionHeader
        title="Inventory Management"
        subtitle="Transparent safety stock, reorder points, stockout/overstock risk scoring, and traceable purchase recommendations."
        badges={
          <>
            <LayerBadge layer="recommendation" />
            <ProvenanceBadge provenance="synthetic_simulation" />
          </>
        }
      />

      <div className="callout callout-warn">
        <strong>Data Provenance Notice:</strong> Demand forecasts and supplier lead times come from
        observed Olist data. On-hand stock, incoming POs, and turnover metrics originate from the
        isolated <code>synthetic_simulation</code> inventory layer because Olist does not contain
        warehouse stock ledgers.
      </div>

      <div className="filter-bar">
        <div className="filter-group">
          <label htmlFor="inv-stockout">Stockout Risk</label>
          <select
            id="inv-stockout"
            value={stockoutFilter}
            onChange={(e) => setStockoutFilter(e.target.value)}
          >
            <option value="">All Levels</option>
            <option value="HIGH">HIGH</option>
            <option value="MEDIUM">MEDIUM</option>
            <option value="LOW">LOW</option>
          </select>
        </div>

        <div className="filter-group">
          <label htmlFor="inv-overstock">Overstock Risk</label>
          <select
            id="inv-overstock"
            value={overstockFilter}
            onChange={(e) => setOverstockFilter(e.target.value)}
          >
            <option value="">All Levels</option>
            <option value="HIGH">HIGH</option>
            <option value="MEDIUM">MEDIUM</option>
            <option value="LOW">LOW</option>
          </select>
        </div>

        <div className="filter-group">
          <label htmlFor="inv-category">Category</label>
          <select
            id="inv-category"
            value={categoryFilter}
            onChange={(e) => setCategoryFilter(e.target.value)}
          >
            <option value="">All Categories</option>
            {availableCategories.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
        </div>
      </div>

      {loading && <LoadingState message="Loading inventory risk & recommendations..." />}
      {error && <ErrorState message={error} onRetry={() => void loadData()} />}

      {!loading && !error && overview && (
        <>
          <div className="kpi-grid">
            <KpiCard
              label="Tracked High-Velocity SKUs"
              value={formatNumber(overview.tracked_skus)}
              subtext={`Snapshot: ${overview.evaluation_date}`}
            />
            <KpiCard
              label="Total On-Hand / Incoming"
              value={`${formatNumber(overview.total_on_hand_units)} / ${formatNumber(overview.total_incoming_units)}`}
              subtext="Simulated warehouse units"
            />
            <KpiCard
              label="Avg DIO / Turnover"
              value={`${overview.avg_dio_days.toFixed(1)}d`}
              subtext={`Annualized Turnover: ${overview.avg_annualized_turnover.toFixed(2)}x`}
            />
            <KpiCard
              label="High Stockout Risk SKUs"
              value={formatNumber(overview.high_stockout_risk_skus)}
              subtext={`Medium Risk: ${overview.medium_stockout_risk_skus}`}
            />
            <KpiCard
              label="High Overstock Risk SKUs"
              value={formatNumber(overview.high_overstock_risk_skus)}
              subtext={`Avg 30d Stockout Rate: ${overview.avg_stockout_rate_30d_pct.toFixed(2)}%`}
            />
            <KpiCard
              label="Reorder Units Recommended"
              value={formatNumber(overview.total_recommended_reorder_units)}
              subtext={`REORDER SKUs: ${overview.reorder_recommendations}`}
            />
          </div>

          <div className="card-grid-2">
            <div className="card">
              <div className="card-header">
                <h3>Inventory Position vs. Reorder Point (Top 12 Priority SKUs)</h3>
              </div>
              <PlotlyChart
                data={[
                  {
                    x: topChartSkus.map((s) => s.product_id.slice(0, 8)),
                    y: topChartSkus.map((s) => s.inventory_position),
                    type: "bar",
                    name: "Inventory Position",
                    marker: { color: "#2563eb" },
                  },
                  {
                    x: topChartSkus.map((s) => s.product_id.slice(0, 8)),
                    y: topChartSkus.map((s) => s.reorder_point),
                    type: "bar",
                    name: "Reorder Point (ROP)",
                    marker: { color: "#dc2626" },
                  },
                ]}
                layout={{
                  barmode: "group",
                  yaxis: { title: { text: "Units" } },
                  xaxis: { title: { text: "SKU Prefix" } },
                }}
              />
            </div>

            <div className="card">
              <div className="card-header">
                <h3>Recommended Action Distribution</h3>
              </div>
              <PlotlyChart
                data={[
                  {
                    x: ["REORDER", "HOLD", "REDUCE_ORDER"],
                    y: [
                      overview.reorder_recommendations,
                      overview.hold_recommendations,
                      overview.reduce_order_recommendations,
                    ],
                    type: "bar",
                    marker: { color: ["#dc2626", "#16a34a", "#d97706"] },
                  },
                ]}
                layout={{ yaxis: { title: { text: "SKU Count" } } }}
              />
            </div>
          </div>

          {selectedDetail && (
            <div className="card" style={{ marginTop: 20 }}>
              <div className="card-header">
                <h3>
                  Explainable Recommendation Audit: <span className="mono">{selectedDetail.product_id}</span>
                </h3>
                <div className="badge-row">
                  <RiskBadge level={selectedDetail.recommended_action} />
                  <ProvenanceBadge provenance={selectedDetail.data_provenance} />
                </div>
              </div>
              {detailLoading ? (
                <p>Loading audit trace...</p>
              ) : (
                <>
                  <p style={{ marginTop: 0, fontSize: "0.92rem" }}>{selectedDetail.explanation}</p>
                  <div className="kpi-grid" style={{ marginBottom: 0 }}>
                    <KpiCard
                      label="Inventory Position"
                      value={`${selectedDetail.inventory_position.net_inventory_position} units`}
                      subtext={`On-Hand ${selectedDetail.inventory_position.on_hand_qty} + Incoming ${selectedDetail.inventory_position.incoming_qty} - Reserved ${selectedDetail.inventory_position.reserved_qty}`}
                    />
                    <KpiCard
                      label="Forecast Daily Demand"
                      value={`${selectedDetail.forecast_summary.expected_daily_demand.toFixed(2)} / day`}
                      subtext={`Model: ${selectedDetail.forecast_summary.model_name}`}
                    />
                    <KpiCard
                      label="Supplier Lead Time"
                      value={`${selectedDetail.lead_time_summary.avg_lead_time_days.toFixed(1)}d`}
                      subtext={`Std Dev: ${selectedDetail.lead_time_summary.lead_time_std_days.toFixed(1)}d | CSL: ${(selectedDetail.lead_time_summary.target_service_level * 100).toFixed(0)}%`}
                    />
                    <KpiCard
                      label="Safety Stock / ROP"
                      value={`${selectedDetail.computed_thresholds.safety_stock.toFixed(1)} / ${selectedDetail.computed_thresholds.reorder_point.toFixed(1)}`}
                      subtext={`Order Qty: ${selectedDetail.recommended_order_qty} units`}
                    />
                  </div>
                </>
              )}
            </div>
          )}

          <div className="card" style={{ marginTop: 20 }}>
            <div className="card-header">
              <h3>SKU Inventory Risk Table (Click any row to inspect calculation trace)</h3>
            </div>
            <div className="table-wrapper">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Product ID</th>
                    <th>Category</th>
                    <th>On-Hand</th>
                    <th>Incoming</th>
                    <th>Demand/d</th>
                    <th>Safety Stock</th>
                    <th>ROP</th>
                    <th>Days of Supply</th>
                    <th>Stockout Risk</th>
                    <th>Overstock Risk</th>
                    <th>Action</th>
                    <th>Order Qty</th>
                  </tr>
                </thead>
                <tbody>
                  {skus.map((s) => (
                    <tr
                      key={s.product_id}
                      className="clickable"
                      onClick={() => void loadDetail(s.product_id)}
                    >
                      <td className="mono">{s.product_id}</td>
                      <td>{s.category}</td>
                      <td>{s.on_hand_qty}</td>
                      <td>{s.incoming_qty}</td>
                      <td>{s.expected_daily_demand.toFixed(2)}</td>
                      <td>{s.safety_stock.toFixed(1)}</td>
                      <td>{s.reorder_point.toFixed(1)}</td>
                      <td>{s.days_of_supply !== null ? `${s.days_of_supply.toFixed(1)}d` : "N/A"}</td>
                      <td>
                        <RiskBadge level={s.stockout_risk} />
                      </td>
                      <td>
                        <RiskBadge level={s.overstock_risk} />
                      </td>
                      <td>
                        <RiskBadge level={s.recommended_action} />
                      </td>
                      <td>{s.recommended_order_qty}</td>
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