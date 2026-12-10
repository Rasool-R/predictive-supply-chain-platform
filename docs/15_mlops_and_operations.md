# MLOps, Containerization & Operations Guide

---

## 1. Experiment Tracking & Reproducibility (MLflow)

All forecasting benchmarks and trained model artifacts are tracked in **MLflow**:

- **Tracking URI:** Configurable via `MLFLOW_TRACKING_URI` (defaults to local SQLite store `sqlite:///mlruns/mlflow.db` or `http://mlflow:5000` inside Docker Compose).
- **Logged Metadata:**
  - Deterministic SHA-256 dataset fingerprint (`rows`, `columns`, `series_count`, date range, cumulative demand).
  - Hyperparameters for statistical baselines, Random Forest, XGBoost, and PatchTST.
  - Walk-forward evaluation metrics (`MAE`, `RMSE`, `WAPE`, `MASE`, `Bias`, `90% PICP`).
  - Serialized model artifacts (`xgboost_demand_forecaster.joblib`, `patchtst_model.keras`, and calibration metadata).

Run experiment logging and operational monitoring checks:

```bash
python scripts/run_mlops_pipeline.py
```

Launch the local MLflow UI:

```bash
mlflow ui --backend-store-uri sqlite:///mlruns/mlflow.db --port 5000
```

---

## 2. Model & Data Monitoring

`src/ml/mlops/monitoring.py` evaluates four operational signals and emits `data/processed/monitoring_report.json`:

| Signal | Method | Alert Threshold |
| :--- | :--- | :--- |
| **Input Data Quality** | Checks duplicate keys, negative demand, calendar date gaps, and post-warmup missing feature rates. | `FAIL` on duplicates, negative demand, or missing feature rate $> 5\%$. |
| **Data Drift (PSI)** | Population Stability Index comparing trailing 60-day demand distribution against prior 180-day reference window. | `MODERATE`: $0.10 \le \text{PSI} < 0.25$; `HIGH`: $\text{PSI} \ge 0.25$. |
| **Forecast Error Degradation** | Compares latest walk-forward fold WAPE against prior folds' mean WAPE per model. | `WARN` when WAPE degrades by $> 5.0$ percentage points. |
| **Inference & Query Latency** | Measures mean, p95, and max execution latency (ms) for forecast artifact reads and database extraction. | Logged continuously; HTTP request latency exposed via `X-Process-Time-Ms`. |

---

## 3. Local Containerized Stack (Docker Compose)

`docker-compose.yml` orchestrates four reproducible local services without Kubernetes complexity:

| Service | Container | Port | Role |
| :--- | :--- | ---: | :--- |
| `postgres` | `supply_chain_postgres` | `5432` | Canonical PostgreSQL 16 database with health checks and persistent volume. |
| `mlflow` | `supply_chain_mlflow` | `5000` | MLflow tracking server backed by `./mlruns`. |
| `backend` | `supply_chain_backend` | `8000` | FastAPI application serving `/api/v1/*`, `/health`, and `/docs`. |
| `frontend` | `supply_chain_frontend` | `3000` | Nginx-served React/TypeScript/Plotly dashboard proxying `/api/` to `backend`. |

Start the full stack:

```bash
docker compose up --build -d
docker compose ps
```

---

## 4. Continuous Integration (GitHub Actions)

`.github/workflows/ci.yml` executes automatically on pushes and pull requests to `main`:

1. **`backend-lint-and-tests`:** Runs `ruff check src tests scripts`, verifies PostgreSQL 16 schema initialization (`python -m src.db.init_db`), and runs unit, forecasting, MLOps, and mocked API tests via Pytest.
2. **`frontend-typecheck-and-build`:** Installs Node 20 dependencies, executes `npm run typecheck`, and validates `npm run build`.

---

## 5. Security & Configuration Hygiene

- Secrets and credentials are loaded exclusively via `.env` (git-ignored); only `.env.example` is committed.
- All database access uses parameterized SQLAlchemy queries.
- All API query inputs are validated via FastAPI and Pydantic v2 schemas.