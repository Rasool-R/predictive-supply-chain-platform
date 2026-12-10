# End-to-End Demo Scenarios & Verification Checklist

Use this walkthrough to demonstrate the complete platform live (locally or via Docker Compose) and verify system integrity across every layer.

---

## 1. Pre-Demo Verification Commands (PowerShell)

```powershell
# 1. Activate environment
.\.venv\Scripts\Activate.ps1

# 2. Verify code quality and automated tests
ruff check src tests scripts
pytest -v

# 3. Verify frontend TypeScript & production bundle
Push-Location frontend
npm run typecheck
npm run build
Pop-Location

# 4. Verify Docker Compose configuration
docker compose config -q

# 5. Inspect latest MLOps monitoring summary
Get-Content data\processed\monitoring_report.json | Select-Object -First 45
```

---

## 2. Live API Smoke Checks (`http://localhost:8000`)

Start the backend (`uvicorn src.api.main:app --port 8000`) or Docker Compose stack, then verify:

```powershell
# Health & dependency status
Invoke-RestMethod http://localhost:8000/health | ConvertTo-Json -Depth 4

# Executive cross-domain overview
Invoke-RestMethod http://localhost:8000/api/v1/overview | ConvertTo-Json -Depth 3

# Walk-forward model comparison (confirm PatchTST leads at 38.16% WAPE)
(Invoke-RestMethod http://localhost:8000/api/v1/forecasts/evaluation).category_benchmark | Format-Table

# Target 28-day PatchTST forecast for health_beauty
(Invoke-RestMethod "http://localhost:8000/api/v1/forecasts/health_beauty?model_name=PatchTST&horizon_days=7").forecast | Format-Table

# Top explainable REORDER recommendation
(Invoke-RestMethod "http://localhost:8000/api/v1/inventory/recommendations?action=REORDER&limit=1").items[0] | ConvertTo-Json -Depth 4

# Anomaly governance summary
Invoke-RestMethod http://localhost:8000/api/v1/anomalies/summary | ConvertTo-Json -Depth 4
```

Interactive Swagger UI: `http://localhost:8000/docs`

---

## 3. Guided Dashboard Walkthrough (`http://localhost:5173` or `http://localhost:3000`)

1. **Executive Overview:** Verify `API Status: OK` in the sidebar footer, headline observed revenue (`13.45M BRL`), real supplier OTD rate, simulated reorder counts, and the Governance Separation banner.
2. **Sales Analytics:** Switch granularity (`Daily` / `Weekly` / `Monthly`) and filter by `health_beauty` to observe live SQL filtering on trends, day-of-week seasonality, state rankings, and top SKUs.
3. **Customer Analytics:** Highlight the **CLV Data Guardrail** callout (`3.03%` repeat rate $\rightarrow$ `Predictive CLV: NO`), inspect the Cohort Retention heatmap (`M+1` to `M+8`), and click **Load K-Means / Ward / DBSCAN** to inspect cluster profiles.
4. **Demand Forecasting:** Select `ALL_MARKETPLACE` and `health_beauty`, toggle between `PatchTST` and `XGBoost`, and adjust horizon (`7d` / `14d` / `28d`) to view observed history smoothly transitioning into point forecasts and 90% prediction bands.
5. **Inventory Management:** Filter by `Stockout Risk = HIGH`, verify the `Synthetic Simulation` provenance badge, and click any SKU row to open the **Explainable Recommendation Audit** card showing exact `Safety Stock`, `ROP`, lead time, and rationale.
6. **Supply Chain Analytics:** Filter by `Risk Tier = HIGH` to inspect real underperforming sellers with low OTD rates and high lead-time variance.
7. **Anomaly Monitoring:** Filter across `Demand Shifts`, `Order Patterns (Isolation Forest)`, and `Inventory Movements`, verifying every alert is labeled `investigation_trigger` with provenance and plain-English explanation.
8. **Model Performance:** Show the grouped WAPE comparison chart and horizon degradation plot confirming **PatchTST (`38.16%`)** outperforms statistical baselines and tree models.

---

## 4. MLflow Tracking UI Walkthrough (`http://localhost:5000`)

```powershell
mlflow ui --backend-store-uri sqlite:///mlruns/mlflow.db --port 5000
```
- Open the `demand_forecasting` experiment.
- Sort runs by `category_wape_pct` ascending to confirm `walk_forward_PatchTST` (`38.16%`) ranks first.
- Click into `walk_forward_PatchTST` to inspect logged hyperparameters, `dataset_sha256` tag (`7645784af9c2ea32`), and stored Keras artifacts (`patchtst_model.keras`, `patchtst_metadata.json`).