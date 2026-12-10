import { useEffect, useState } from "react";
import { apiClient } from "../api/client";
import type { ForecastModelsResponse, TargetForecastResponse } from "../api/types";
import {
  ErrorState,
  formatNumber,
  KpiCard,
  LayerBadge,
  LoadingState,
  SectionHeader,
} from "../components/CommonUI";
import { PlotlyChart } from "../components/PlotlyChart";

export function DemandForecasting() {
  const [catalog, setCatalog] = useState<ForecastModelsResponse | null>(null);
  const [targetId, setTargetId] = useState("ALL_MARKETPLACE");
  const [customSkuInput, setCustomSkuInput] = useState("");
  const [modelName, setModelName] = useState<"PatchTST" | "XGBoost">("PatchTST");
  const [horizonDays, setHorizonDays] = useState(28);
  const [lookbackDays, setLookbackDays] = useState(90);

  const [forecastData, setForecastData] = useState<TargetForecastResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void apiClient
      .getForecastModels()
      .then((res) => setCatalog(res))
      .catch(() => {
        // fallback handled by primary target query
      });
  }, []);

  const loadForecast = async (activeTarget: string) => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiClient.getTargetForecast(
        activeTarget,
        modelName,
        horizonDays,
        lookbackDays
      );
      setForecastData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load demand forecast");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadForecast(targetId);
  }, [targetId, modelName, horizonDays, lookbackDays]);

  const totalPredicted = forecastData
    ? forecastData.forecast.reduce((acc, p) => acc + p.y_pred, 0)
    : 0;
  const avgDailyPredicted =
    forecastData && forecastData.forecast.length > 0
      ? totalPredicted / forecastData.forecast.length
      : 0;
  const totalLower = forecastData
    ? forecastData.forecast.reduce((acc, p) => acc + p.lower_90, 0)
    : 0;
  const totalUpper = forecastData
    ? forecastData.forecast.reduce((acc, p) => acc + p.upper_90, 0)
    : 0;

  return (
    <div>
      <SectionHeader
        title="Demand Forecasting"
        subtitle="Multi-horizon daily demand predictions with empirical 90% prediction intervals comparing PatchTST and XGBoost."
        badges={<LayerBadge layer="predicted" />}
      />

      <div className="filter-bar">
        <div className="filter-group">
          <label htmlFor="fc-series">Category / Marketplace Series</label>
          <select
            id="fc-series"
            value={catalog?.available_series.includes(targetId) ? targetId : ""}
            onChange={(e) => {
              if (e.target.value) {
                setCustomSkuInput("");
                setTargetId(e.target.value);
              }
            }}
          >
            {(catalog?.available_series ?? ["ALL_MARKETPLACE", "health_beauty"]).map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>
        </div>

        <div className="filter-group">
          <label htmlFor="fc-sku">Or Inspect Specific Product ID (SKU)</label>
          <div style={{ display: "flex", gap: 6 }}>
            <input
              id="fc-sku"
              type="text"
              placeholder="Paste product_id..."
              value={customSkuInput}
              onChange={(e) => setCustomSkuInput(e.target.value)}
            />
            <button
              type="button"
              className="btn-primary"
              onClick={() => {
                if (customSkuInput.trim()) setTargetId(customSkuInput.trim());
              }}
            >
              Lookup
            </button>
          </div>
        </div>

        <div className="filter-group">
          <label htmlFor="fc-model">Model</label>
          <select
            id="fc-model"
            value={modelName}
            onChange={(e) => setModelName(e.target.value as "PatchTST" | "XGBoost")}
          >
            <option value="PatchTST">PatchTST (TF/Keras)</option>
            <option value="XGBoost">XGBoost (Causal Features)</option>
          </select>
        </div>

        <div className="filter-group">
          <label htmlFor="fc-horizon">Horizon (Days)</label>
          <select
            id="fc-horizon"
            value={horizonDays}
            onChange={(e) => setHorizonDays(Number(e.target.value))}
          >
            <option value={7}>7 Days</option>
            <option value={14}>14 Days</option>
            <option value={28}>28 Days</option>
          </select>
        </div>

        <div className="filter-group">
          <label htmlFor="fc-lookback">History Context</label>
          <select
            id="fc-lookback"
            value={lookbackDays}
            onChange={(e) => setLookbackDays(Number(e.target.value))}
          >
            <option value={60}>60 Days</option>
            <option value={90}>90 Days</option>
            <option value={180}>180 Days</option>
          </select>
        </div>
      </div>

      {loading && <LoadingState message="Loading historical demand and model forecast..." />}
      {error && <ErrorState message={error} onRetry={() => void loadForecast(targetId)} />}

      {!loading && !error && forecastData && (
        <>
          <div className="callout">
            <strong>Predictive Estimate Notice:</strong> Forecast values represent statistical
            demand estimates with 90% walk-forward calibrated residual intervals—not guaranteed
            sales. Target type: <code>{forecastData.target_type}</code> (resolved series:{" "}
            <code>{forecastData.resolved_series_id}</code>, scale factor:{" "}
            <code>{forecastData.scale_factor}</code>).
          </div>

          <div className="kpi-grid">
            <KpiCard
              label={`Predicted ${horizonDays}d Total`}
              value={`${formatNumber(totalPredicted, 1)} units`}
              subtext={`Model: ${forecastData.model_name}`}
            />
            <KpiCard
              label="Expected Daily Mean"
              value={`${formatNumber(avgDailyPredicted, 2)} units/day`}
            />
            <KpiCard
              label="90% Interval Lower Sum"
              value={`${formatNumber(totalLower, 1)} units`}
            />
            <KpiCard
              label="90% Interval Upper Sum"
              value={`${formatNumber(totalUpper, 1)} units`}
            />
          </div>

          <div className="card">
            <div className="card-header">
              <h3>
                Historical Observed Demand vs. {forecastData.model_name} Forecast (
                {forecastData.target_id})
              </h3>
              <LayerBadge layer="predicted" />
            </div>
            <PlotlyChart
              height={400}
              data={[
                {
                  x: forecastData.historical.map((h) => h.date),
                  y: forecastData.historical.map((h) => h.actual_demand),
                  type: "scatter",
                  mode: "lines",
                  name: "Observed Historical Demand",
                  line: { color: "#0f172a", width: 2 },
                },
                {
                  x: forecastData.forecast.map((f) => f.date),
                  y: forecastData.forecast.map((f) => f.upper_90),
                  type: "scatter",
                  mode: "lines",
                  name: "90% Upper Bound",
                  line: { width: 0 },
                  showlegend: false,
                },
                {
                  x: forecastData.forecast.map((f) => f.date),
                  y: forecastData.forecast.map((f) => f.lower_90),
                  type: "scatter",
                  mode: "lines",
                  name: "90% Prediction Interval",
                  fill: "tonexty",
                  fillcolor: "rgba(37, 99, 235, 0.16)",
                  line: { width: 0 },
                },
                {
                  x: forecastData.forecast.map((f) => f.date),
                  y: forecastData.forecast.map((f) => f.y_pred),
                  type: "scatter",
                  mode: "lines+markers",
                  name: `${forecastData.model_name} Point Forecast`,
                  line: { color: "#2563eb", width: 2.5 },
                },
              ]}
              layout={{
                xaxis: { title: { text: "Date" } },
                yaxis: { title: { text: "Daily Units" } },
              }}
            />
          </div>
        </>
      )}
    </div>
  );
}