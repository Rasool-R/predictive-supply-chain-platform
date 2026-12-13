import { useEffect, useState } from "react";
import { apiClient } from "../api/client";
import type {
  ForecastEvaluationResponse,
  MonitoringStatusResponse,
} from "../api/types";
import {
  ErrorState,
  KpiCard,
  LayerBadge,
  LoadingState,
  ProvenanceBadge,
  RiskBadge,
  SectionHeader,
} from "../components/CommonUI";
import { PlotlyChart } from "../components/PlotlyChart";

export function ModelPerformance() {
  const [evaluation, setEvaluation] = useState<ForecastEvaluationResponse | null>(null);
  const [monitoring, setMonitoring] = useState<MonitoringStatusResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = async () => {
    setLoading(true);
    setError(null);
    try {
      const [evalRes, monRes] = await Promise.all([
        apiClient.getForecastEvaluation(),
        apiClient.getMonitoringStatus().catch(() => null),
      ]);
      setEvaluation(evalRes);
      setMonitoring(monRes);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load model evaluation metrics");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadData();
  }, []);

  if (loading) return <LoadingState message="Loading walk-forward model evaluation..." />;
  if (error || !evaluation) {
    return <ErrorState message={error ?? "No benchmark data"} onRetry={() => void loadData()} />;
  }

  const bestCat = evaluation.category_benchmark[0];
  const bestMkt = evaluation.marketplace_benchmark[0];
  const patchCat = evaluation.category_benchmark.find((r) => r.model_name === "PatchTST");
  const xgbCat = evaluation.category_benchmark.find((r) => r.model_name === "XGBoost");

  const modelNames = evaluation.category_benchmark.map((r) => r.model_name);
  const mktMap = new Map(evaluation.marketplace_benchmark.map((r) => [r.model_name, r.wape_pct]));

  const focusModels = ["ExponentialSmoothing_7d", "XGBoost", "PatchTST", "RandomForest"];
  const horizonBuckets = ["1-7d (Short)", "8-14d (Medium)", "15-28d (Extended)"];
  const horizonLookup = new Map<string, number>();
  for (const row of evaluation.horizon_breakdown) {
    horizonLookup.set(`${row.model_name}|${row.horizon_bucket}`, row.wape_pct);
  }

  const monBadgeLevel =
    monitoring?.overall_status === "FAIL"
      ? "HIGH"
      : monitoring?.overall_status === "WARN"
        ? "MEDIUM"
        : "LOW";

  return (
    <div>
      <SectionHeader
        title="Model Performance"
        subtitle="Chronological 4-fold walk-forward validation, MLflow Model Registry status, and production drift/quality monitoring."
        badges={
          <>
            <LayerBadge layer="predicted" />
            <ProvenanceBadge provenance={evaluation.data_provenance} />
          </>
        }
      />

      <div className="kpi-grid">
        {bestCat && (
          <KpiCard
            label="Best Category Model (WAPE)"
            value={`${bestCat.wape_pct.toFixed(2)}%`}
            subtext={`${bestCat.model_name} (MASE: ${bestCat.mase.toFixed(2)})`}
          />
        )}
        {bestMkt && (
          <KpiCard
            label="Best Marketplace Model (WAPE)"
            value={`${bestMkt.wape_pct.toFixed(2)}%`}
            subtext={`${bestMkt.model_name} (Bias: ${bestMkt.bias_pct.toFixed(2)}%)`}
          />
        )}
        {patchCat && (
          <KpiCard
            label="PatchTST Category WAPE"
            value={`${patchCat.wape_pct.toFixed(2)}%`}
            subtext={`Bias: ${patchCat.bias_pct.toFixed(2)}% | 90% PICP: ${patchCat.picp_90_pct !== null ? `${patchCat.picp_90_pct.toFixed(1)}%` : "N/A"}`}
          />
        )}
        {xgbCat && (
          <KpiCard
            label="XGBoost Category WAPE"
            value={`${xgbCat.wape_pct.toFixed(2)}%`}
            subtext={`Bias: ${xgbCat.bias_pct.toFixed(2)}% | 90% PICP: ${xgbCat.picp_90_pct !== null ? `${xgbCat.picp_90_pct.toFixed(1)}%` : "N/A"}`}
          />
        )}
      </div>

      <div className="card-grid-2">
        <div className="card">
          <div className="card-header">
            <h3>WAPE (%) Comparison: Category vs. Total Marketplace</h3>
          </div>
          <PlotlyChart
            data={[
              {
                x: modelNames,
                y: evaluation.category_benchmark.map((r) => r.wape_pct),
                type: "bar",
                name: "12 Top Categories WAPE (%)",
                marker: { color: "#2563eb" },
              },
              {
                x: modelNames,
                y: modelNames.map((m) => mktMap.get(m) ?? null),
                type: "bar",
                name: "ALL_MARKETPLACE WAPE (%)",
                marker: { color: "#0d9488" },
              },
            ]}
            layout={{
              barmode: "group",
              yaxis: { title: { text: "WAPE (%) — Lower is Better" } },
              xaxis: { tickangle: -18 },
              margin: { t: 28, r: 20, b: 84, l: 58 },
            }}
          />
        </div>

        <div className="card">
          <div className="card-header">
            <h3>Horizon Error Degradation (Category WAPE %)</h3>
          </div>
          <PlotlyChart
            data={focusModels.map((model) => ({
              x: horizonBuckets,
              y: horizonBuckets.map((b) => horizonLookup.get(`${model}|${b}`) ?? null),
              type: "scatter" as const,
              mode: "lines+markers" as const,
              name: model,
            }))}
            layout={{
              yaxis: { title: { text: "WAPE (%)" } },
              xaxis: { title: { text: "Forecast Horizon Window" } },
            }}
          />
        </div>
      </div>

      {monitoring && (
        <div className="card" style={{ marginTop: 20 }}>
          <div className="card-header">
            <h3>MLflow Model Registry &amp; Production Monitoring</h3>
            <RiskBadge level={monBadgeLevel} />
          </div>
          <div className="kpi-grid">
            {monitoring.model_registry && (
              <KpiCard
                label="Champion Registered Model"
                value={`${monitoring.model_registry.model_name} (v${monitoring.model_registry.version})`}
                subtext={`${monitoring.model_registry.model_uri} | SHA: ${monitoring.model_registry.dataset_sha256}`}
              />
            )}
            <KpiCard
              label="Input Data Quality"
              value={monitoring.data_quality.status}
              subtext={`Rows: ${monitoring.data_quality.total_rows.toLocaleString()} | Duplicates: ${monitoring.data_quality.duplicate_keys}`}
            />
            <KpiCard
              label="PSI Distribution Drift"
              value={`${monitoring.data_drift.high_drift_series_count} High / ${monitoring.data_drift.moderate_drift_series_count} Mod`}
              subtext={`Window: ${monitoring.data_drift.recent_window}`}
            />
            <KpiCard
              label="Fold WAPE Degradation"
              value={monitoring.forecast_degradation.status}
              subtext={`Threshold: +${monitoring.forecast_degradation.wape_degradation_threshold_pct}% pts`}
            />
          </div>

          {monitoring.data_drift.series_drift.length > 0 && (
            <div className="table-wrapper">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Series ID</th>
                    <th>Reference Mean</th>
                    <th>Recent Mean</th>
                    <th>Mean Shift (%)</th>
                    <th>PSI Score</th>
                    <th>Drift Level</th>
                  </tr>
                </thead>
                <tbody>
                  {monitoring.data_drift.series_drift.slice(0, 6).map((d) => (
                    <tr key={d.series_id}>
                      <td>
                        <strong>{d.series_id}</strong>
                      </td>
                      <td>{d.reference_mean.toFixed(2)}</td>
                      <td>{d.recent_mean.toFixed(2)}</td>
                      <td>{d.mean_shift_pct > 0 ? `+${d.mean_shift_pct.toFixed(2)}%` : `${d.mean_shift_pct.toFixed(2)}%`}</td>
                      <td>{d.psi.toFixed(4)}</td>
                      <td>
                        <RiskBadge level={d.drift_level} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      <div className="card" style={{ marginTop: 20 }}>
        <div className="card-header">
          <h3>Category-Level Walk-Forward Benchmark (12 Top Categories, 28d Horizon)</h3>
        </div>
        <div className="table-wrapper">
          <table className="data-table">
            <thead>
              <tr>
                <th>Model</th>
                <th>MAE</th>
                <th>RMSE</th>
                <th>WAPE (%)</th>
                <th>MASE</th>
                <th>Forecast Bias (%)</th>
                <th>90% Interval Coverage (PICP)</th>
              </tr>
            </thead>
            <tbody>
              {evaluation.category_benchmark.map((r) => (
                <tr key={r.model_name}>
                  <td>
                    <strong>{r.model_name}</strong>
                  </td>
                  <td>{r.mae.toFixed(2)}</td>
                  <td>{r.rmse.toFixed(2)}</td>
                  <td>{r.wape_pct.toFixed(2)}%</td>
                  <td>{r.mase.toFixed(3)}</td>
                  <td>{r.bias_pct.toFixed(2)}%</td>
                  <td>{r.picp_90_pct !== null ? `${r.picp_90_pct.toFixed(2)}%` : "N/A"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <h3>Total Marketplace Benchmark (ALL_MARKETPLACE, 28d Horizon)</h3>
        </div>
        <div className="table-wrapper">
          <table className="data-table">
            <thead>
              <tr>
                <th>Model</th>
                <th>MAE</th>
                <th>RMSE</th>
                <th>WAPE (%)</th>
                <th>MASE</th>
                <th>Forecast Bias (%)</th>
                <th>90% Interval Coverage (PICP)</th>
              </tr>
            </thead>
            <tbody>
              {evaluation.marketplace_benchmark.map((r) => (
                <tr key={r.model_name}>
                  <td>
                    <strong>{r.model_name}</strong>
                  </td>
                  <td>{r.mae.toFixed(2)}</td>
                  <td>{r.rmse.toFixed(2)}</td>
                  <td>{r.wape_pct.toFixed(2)}%</td>
                  <td>{r.mase.toFixed(3)}</td>
                  <td>{r.bias_pct.toFixed(2)}%</td>
                  <td>{r.picp_90_pct !== null ? `${r.picp_90_pct.toFixed(2)}%` : "N/A"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}