<div align="center">

# 📦 Predictive Intelligence & Supply Chain Analytics Platform

**From raw e-commerce orders to explainable inventory decisions — an end-to-end analytics, forecasting, and MLOps platform.**

[![CI](https://github.com/Rasool-R/predictive-supply-chain-platform/actions/workflows/ci.yml/badge.svg)](https://github.com/Rasool-R/predictive-supply-chain-platform/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-Pydantic%20v2-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React%2018-TypeScript%20%2B%20Vite-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![TensorFlow](https://img.shields.io/badge/TensorFlow-Keras%20PatchTST-FF6F00?logo=tensorflow&logoColor=white)](https://www.tensorflow.org/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![MLflow](https://img.shields.io/badge/MLflow-Tracking%20%2B%20Registry-0194E2?logo=mlflow&logoColor=white)](https://mlflow.org/)
[![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)](https://docs.docker.com/compose/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

[Highlights](#-highlights) •
[Results](#-verified-results) •
[Architecture](#-architecture) •
[Quickstart](#-quickstart) •
[API](#-rest-api) •
[Dashboard](#-dashboard) •
[Docs](#-documentation)

</div>

---

## 🎯 What is this?

This platform answers four questions a supply chain team asks every day — on real marketplace data from the **Brazilian Olist E-Commerce dataset** (2017-01-01 → 2018-08-31):

| Question | Answer layer | Badge |
| :--- | :--- | :---: |
| **What happened?** | SQL-backed sales, customer, and supplier analytics | `observed` |
| **What will happen?** | Walk-forward-validated 28-day demand forecasts | `predicted` |
| **What looks wrong?** | Unsupervised anomaly detection as investigation triggers | `predicted` |
| **What should we do?** | Explainable `REORDER` / `HOLD` / `REDUCE_ORDER` recommendations | `recommendation` |

Its defining design principle is **honest data governance**: observed facts, ML predictions, and operational recommendations are kept strictly separate, and every payload carries its provenance — real marketplace records (`observed_real`) are never mixed with the isolated warehouse simulation (`synthetic_simulation`).

---

## ✨ Highlights

<table>
<tr>
<td width="50%" valign="top">

### 🗄️ Reproducible Data Engineering
- Normalized **12-table** PostgreSQL schema (10 observed/reference + 2 isolated `synthetic_*` tables) via SQLAlchemy 2.0
- **22 automated pre-load checks** — primary keys, foreign keys, domain rules, calendar coverage
- Atomic `psycopg3` native `COPY` loading of >1.5M raw source rows

### 📊 Descriptive & Customer Analytics
- Sales KPIs, multi-granularity trends, day-of-week/holiday seasonality, Pareto rankings, regional performance
- RFM segmentation, **K-Means / Ward / DBSCAN** benchmarks, cohort retention matrix
- A built-in **CLV feasibility guardrail** that refuses to fabricate predictive CLV on unsuitable data

### 🔮 Multi-Model Demand Forecasting
- **4-fold walk-forward** validation (28-day horizon, 14-day step), zero future-target leakage
- Naive · Seasonal Naive · Moving Average · Holt-Winters · Random Forest · XGBoost · **custom PatchTST (TensorFlow/Keras) with RevIN** and empirical 90% prediction intervals

</td>
<td width="50%" valign="top">

### 🏭 Inventory & Supply Chain Intelligence
- Supplier reliability scoring: on-time delivery, mean/std lead time, risk tiers
- Transparent **Safety Stock → Reorder Point → Days of Supply** engine with auditable JSON recommendation payloads

### 🚨 Anomaly Monitoring
- Causal rolling **Median/MAD + IQR** detector for daily demand (fixes Black Friday variance masking)
- Multivariate **Isolation Forest** for abnormal orders; robust MAD Z-score for stock movements
- Alerts are *investigation triggers*, never auto-labelled incidents

### 🚀 Full-Stack Delivery & MLOps
- Layered **FastAPI** backend (`Router → Service → Repository`), Pydantic v2 contracts, latency headers
- **React + TypeScript + Plotly** dashboard with 8 views
- **MLflow** tracking + model registry (SHA-256 dataset fingerprints), **PSI drift** & WAPE-degradation monitoring
- **Docker Compose** stack and **GitHub Actions** CI

</td>
</tr>
</table>

---

## 📈 Verified Results

All figures below are taken from the project's generated reports in [`docs/`](docs/) (window `2017-01-01` → `2018-08-31`).

### Business baseline (observed)

| Metric | Value |
| :--- | ---: |
| Net revenue (BRL) | `13,449,529.68` |
| Gross order value / GMV (BRL) | `15,683,706.74` |
| Valid orders / units sold | `97,905` / `111,752` |
| Average order value (BRL) | `137.37` |
| Unique active customers | `94,703` |
| Repeat purchase rate (≥ 2 orders) | `3.03%` (`2,874` customers) |
| Predictive CLV supported | `False` — guardrail triggered |
| Active SKUs / median active days per SKU | `32,578` / `1.0` |

> 💡 A median of **one** active selling day per SKU is the evidence behind the project's central modeling decision: forecast at **category level**, then disaggregate to SKUs by observed 90-day share.

### Demand forecasting benchmark

12 top categories, 28-day horizon, 4 walk-forward folds. Lower WAPE is better.

| Rank | Model | WAPE | MAE | MASE |
| :---: | :--- | ---: | ---: | ---: |
| 🥇 | **PatchTST** (Keras + RevIN) | **38.16%** | 5.32 | 1.06 |
| 2 | Exponential Smoothing (7d) | 40.72% | 5.68 | 1.13 |
| 3 | XGBoost | 41.43% | 5.78 | 1.15 |
| 4 | Random Forest | 42.16% | 5.88 | 1.18 |
| 5 | Moving Average (14d) | 44.66% | 6.23 | 1.23 |
| 6 | Seasonal Naive (7d) | 47.14% | 6.58 | 1.31 |
| 7 | Naive | 53.27% | 7.43 | 1.49 |

On total marketplace demand (`ALL_MARKETPLACE`), PatchTST reaches **25.03% WAPE** versus 40.70% for pooled XGBoost — RevIN normalizes each input window independently, avoiding scale-extrapolation bias. The model has 91,804 trainable parameters and runs a full 13-series batch inference in ~150 ms on CPU.

### Inventory, supply chain & anomalies

| Area | Result |
| :--- | :--- |
| **Suppliers** (≥ 20 delivered orders) | 803 evaluated · 92.02% order-weighted OTD · 12.57-day mean lead time · 101 high-risk |
| **Inventory** (100 high-velocity SKUs, simulated) | 36 `REORDER` · 42 `REDUCE_ORDER` · 22 `HOLD` |
| **Demand anomalies** (`z ≥ 3.0`) | 164 alerts, of which 20 coincide with known holiday/Black Friday events |
| **Order anomalies** (Isolation Forest, 1% contamination) | 980 of 97,905 orders flagged |

---

## 🏗️ Architecture

```mermaid
flowchart TB
    subgraph Ingestion["1 · Data Engineering"]
        CSV["Raw Olist CSVs (9 files)"]
        ETL["Transform → 22 validation checks → psycopg3 COPY"]
        CSV --> ETL
    end

    subgraph Storage["2 · PostgreSQL 16"]
        RealDB[("10 observed & reference tables")]
        SynthDB[("2 isolated synthetic_* tables")]
        ETL --> RealDB
        RealDB -. "seeded simulation" .-> SynthDB
    end

    subgraph ML["3 · Analytics, ML & MLOps"]
        SQLMod["SQL analytics<br/>Sales · RFM · Cohorts · Supplier OTD"]
        Forecast["Forecasting<br/>Baselines · XGBoost · PatchTST"]
        InvAnom["Inventory engine &<br/>anomaly detection"]
        MLflow["MLflow tracking & registry<br/>@champion alias"]
        Monitor["Monitoring<br/>data quality · PSI · WAPE drift"]
        RealDB --> SQLMod
        RealDB --> Forecast
        RealDB --> InvAnom
        SynthDB --> InvAnom
        Forecast --> InvAnom
        Forecast --> MLflow
        Forecast --> Monitor
    end

    subgraph Serving["4 · Serving"]
        Artifacts[("Read-only artifacts<br/>Parquet / JSON")]
        API["FastAPI /api/v1/*<br/>Router → Service → Repository"]
        UI["React + TS + Plotly<br/>8 dashboard views"]
        Forecast --> Artifacts
        InvAnom --> Artifacts
        Monitor --> Artifacts
        SQLMod --> API
        Artifacts --> API
        API --> UI
    end
```

### Governance: three layers, never blended

```mermaid
flowchart LR
    Obs["Observed real data<br/>(PostgreSQL)"] --> Desc["Descriptive layer<br/><b>observed</b>"]
    Obs --> Pred["Predictive layer<br/><b>predicted</b><br/>forecasts + anomaly triggers"]
    Synth["Synthetic stock<br/>(synthetic_* tables)"] --> Rec["Decision layer<br/><b>recommendation</b>"]
    Pred --> Rec
    Obs --> Rec
```

The API is **read-only at inference time**: no model training happens inside request handlers. Heavy ML runs offline via CLI scripts and publishes artifacts that the API serves.

---

## 🧠 How the key pieces work

<details>
<summary><b>Forecasting — leakage-free by construction</b></summary>

- **Validation:** rolling-origin walk-forward; every split satisfies `train ≤ cutoff < test` (4 folds, 14-day step, 28-day horizon).
- **Causal features:** lags `1, 2, 3, 7, 14, 21, 28` and rolling windows `7, 14, 28`, all shifted by ≥ 1 day per series. A unit test mutates future targets and asserts the pre-cutoff feature matrix is bit-for-bit identical.
- **PatchTST:** lookback 56 days → 13 overlapping patches (length 8, stride 4) → 2 pre-LayerNorm Transformer blocks (4 heads, `d_model = 64`) → direct 28-step output head. RevIN normalizes/denormalizes each window; early stopping uses a chronological tail split.
- **Metrics:** WAPE, MASE, MAE, RMSE, bias %, and 90% PICP. WAPE/MASE are used instead of MAPE because daily demand hits zero.
- **Why not TFT?** Olist has no price, promotion, or stock-out history, so TFT's covariate machinery would add overfitting risk without benefit.

</details>

<details>
<summary><b>Inventory — every recommendation is auditable</b></summary>

```
Safety Stock  SS  = z(service level) · √( L̄·σ_d² + d̄²·σ_L² )
Reorder Point ROP = d̄ · L̄ + SS
Target stock      = ROP + d̄ · review_cycle
```

- Defaults: **95% service level**, 14-day review cycle; configurable through `InventoryPolicyConfig`.
- `REORDER` when the inventory position falls to or below the ROP; `REDUCE_ORDER` when days-of-supply exceeds 90 *and* position exceeds 2.5× ROP; otherwise `HOLD`.
- Demand statistics come from the champion forecast; lead-time statistics come from **real** supplier history; stock levels come from the **synthetic**, seeded (`seed = 42`) ledger.
- Each recommendation ships with a JSON audit payload: inventory position, forecast summary, lead-time summary, computed thresholds, risk classification, and a plain-language rationale.

</details>

<details>
<summary><b>Anomaly detection — triggers, not verdicts</b></summary>

| Domain | Method | Provenance |
| :--- | :--- | :---: |
| Daily demand shifts | Causal rolling Median/MAD Z-score + IQR | `observed_real` |
| Abnormal orders | Multivariate Isolation Forest | `observed_real` |
| Stock movements | Robust MAD Z-score | `synthetic_simulation` |

A classic rolling mean/std Z-score suffered a **masking effect**: one Black Friday spike inflated the trailing standard deviation for 28 days and hid real drops. The causal median/MAD scale fixes it, and a threshold-sensitivity table measures how many alerts overlap known Brazilian holidays and the Black Friday window. With no ground-truth fraud labels in Olist, every alert is stored with `status = "investigation_trigger"`.

</details>

<details>
<summary><b>MLOps & monitoring</b></summary>

- **Tracking:** each run logs a deterministic SHA-256 dataset fingerprint, hyperparameters, walk-forward metrics, and model artifacts.
- **Registry:** the winning model is registered as `supply_chain_demand_forecaster` and promoted with the `champion` alias.
- **Monitoring** writes `data/processed/monitoring_report.json`:

| Signal | Method | Alert threshold |
| :--- | :--- | :--- |
| Input data quality | Duplicate keys, negative demand, calendar gaps, missing features | `FAIL` on duplicates/negatives or > 5% missing |
| Data drift | PSI: trailing 60 days vs. prior 180 days | `MODERATE` ≥ 0.10 · `HIGH` ≥ 0.25 |
| Forecast degradation | Latest-fold WAPE vs. prior-fold mean | `WARN` if worse by > 5 pp |
| Latency | Mean / p95 / max for artifact reads and DB queries; `X-Process-Time-Ms` on every HTTP response | logged |

</details>

---

## 🚀 Quickstart

### Prerequisites

- Python **3.10+** (CI and Docker use 3.11), Node.js **20+**, Docker & Docker Compose
- The [Olist Brazilian E-Commerce dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) — extract all 9 CSV files into `data/raw/olist/`

### 1 · Clone, set up, and build the data & ML artifacts

```bash
git clone https://github.com/Rasool-R/predictive-supply-chain-platform.git
cd predictive-supply-chain-platform
```

<details open>
<summary><b>macOS / Linux</b></summary>

```bash
python -m venv .venv && source .venv/bin/activate
cp .env.example .env
pip install -e ".[dev]"

docker compose up -d postgres          # start PostgreSQL 16
python -m src.db.init_db               # create the canonical schema
```
</details>

<details>
<summary><b>Windows (PowerShell)</b></summary>

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
Copy-Item .env.example .env
pip install -e ".[dev]"

docker compose up -d postgres
python -m src.db.init_db
```
</details>

Then run the pipelines in order (same on every OS):

```bash
python -m src.data_engineering.pipeline      # validate + load Olist into PostgreSQL
python scripts/generate_eda_report.py        # sales & business analytics report
python scripts/generate_customer_report.py   # RFM, clustering, cohorts
python scripts/run_demand_forecasting.py     # baselines + XGBoost walk-forward
python scripts/run_attention_forecasting.py  # PatchTST + combined benchmark
python scripts/run_inventory_supply_chain.py # supplier scoring + recommendations
python scripts/run_anomaly_detection.py      # demand / order / stock anomalies
python scripts/run_mlops_pipeline.py         # MLflow tracking, registry, monitoring
```

### 2 · Run the application

```bash
# Terminal 1 — API (Swagger UI: http://localhost:8000/docs)
uvicorn src.api.main:app --reload --port 8000

# Terminal 2 — Dashboard (http://localhost:5173)
cd frontend && cp .env.example .env && npm install && npm run dev

# Terminal 3 (optional) — MLflow UI (http://localhost:5000)
mlflow ui --backend-store-uri sqlite:///mlruns/mlflow.db --port 5000
```

### 3 · …or run everything with Docker Compose

After the pipelines above have populated `data/processed/`, `models/`, and PostgreSQL:

```bash
docker compose up --build -d
docker compose ps
```

| Service | URL |
| :--- | :--- |
| 📊 Dashboard (Nginx) | http://localhost:3000 |
| ⚙️ API & Swagger | http://localhost:8000/docs |
| 🧪 MLflow | http://localhost:5000 |
| 🗄️ PostgreSQL | `localhost:5432` |

> The `/health` endpoint reports `ok` only when PostgreSQL is reachable **and** all expected ML artifacts exist; otherwise it reports `degraded`.

### Configuration

Copy `.env.example` to `.env`. Secrets are never committed (`.env` is git-ignored).

| Variable | Default | Purpose |
| :--- | :--- | :--- |
| `APP_ENV`, `LOG_LEVEL` | `development`, `INFO` | Runtime mode and logging |
| `CORS_ORIGINS` | `localhost:5173, :3000, :8080` | Allowed browser origins |
| `POSTGRES_HOST/PORT/DB/USER/PASSWORD` | `localhost` / `5432` / `supply_chain_db` / `sc_admin` / *change me* | Database connection |
| `MLFLOW_TRACKING_URI` | `sqlite:///mlruns/mlflow.db` | MLflow backend |
| `MLFLOW_EXPERIMENT_NAME` | `demand_forecasting` | MLflow experiment |
| `RAW_DATA_DIR`, `INTERIM_DATA_DIR`, `PROCESSED_DATA_DIR` | `data/raw/olist`, `data/interim`, `data/processed` | Data zones |
| `VITE_API_BASE_URL` *(frontend)* | `http://localhost:8000` | API base URL for the dev server |

> ⚠️ Change `POSTGRES_PASSWORD` before exposing the database anywhere beyond your machine.

---

## 🔌 REST API

Interactive docs: **`/docs`** (Swagger) and **`/redoc`**. Errors use a uniform `ErrorResponse` schema (`validation_error`, domain errors, `internal_server_error`).

| Domain | Endpoints (`/api/v1/…` unless noted) |
| :--- | :--- |
| **System** | `GET /health` *(unversioned)* · `GET /overview` |
| **Sales** | `GET /sales/overview` · `/sales/trends` · `/sales/seasonality` · `/sales/categories` · `/sales/products` · `/sales/regions` |
| **Customers** | `GET /customers/metrics` · `/customers/segments` · `/customers/cohorts` · `/customers/retention` |
| **Forecasting** | `GET /forecasts` · `/forecasts/models` · `/forecasts/evaluation` · `/forecasts/{product_id}` |
| **Inventory** | `GET /inventory/overview` · `/inventory/risks` · `/inventory/recommendations` · `/inventory/{product_id}` |
| **Supply chain** | `GET /suppliers` · `/suppliers/performance` · `/supply-chain/risks` |
| **Anomalies** | `GET /anomalies/summary` · `/anomalies` |
| **Monitoring** | `GET /monitoring/status` · `/monitoring/drift` |

```bash
# Model leaderboard from walk-forward validation
curl -s http://localhost:8000/api/v1/forecasts/evaluation | jq '.category_benchmark'

# 7-day PatchTST forecast for a category
curl -s "http://localhost:8000/api/v1/forecasts/health_beauty?model_name=PatchTST&horizon_days=7"

# Highest-priority explainable REORDER recommendation
curl -s "http://localhost:8000/api/v1/inventory/recommendations?action=REORDER&limit=1"
```

---

## 🖥️ Dashboard

Eight interactive views built with React 18, TypeScript, Vite, and Plotly:

| View | What it shows |
| :--- | :--- |
| **Executive Overview** | Cross-domain KPIs from sales, customers, supply chain, inventory, and anomalies |
| **Sales Analytics** | Trends, seasonality, category/product Pareto, regional performance |
| **Customer Analytics** | RFM segments, cohort retention, CLV-feasibility guardrail |
| **Demand Forecasting** | Per-target forecasts with prediction intervals across models |
| **Inventory Management** | Stock-out/overstock risk, safety stock, ROP, recommendations with rationale |
| **Supply Chain Analytics** | Supplier OTD, lead-time variability, risk tiers |
| **Anomaly Monitoring** | Demand, order, and stock investigation triggers with triage context |
| **Model Performance** | Benchmarks, horizon breakdown, drift and degradation status |

Provenance badges (`observed` / `predicted` / `recommendation`, `observed_real` / `synthetic_simulation`) appear on the views so the data's origin is always visible.

---

## 🗂️ Repository Structure

```text
.
├── .github/workflows/ci.yml   # CI: Ruff, schema init, pytest, TS typecheck, Vite build
├── docker/                    # Backend & frontend Dockerfiles, Nginx reverse proxy
├── docker-compose.yml         # postgres · mlflow · backend · frontend
├── docs/                      # 18 numbered reports + index (architecture → demo)
├── frontend/                  # React + TypeScript + Vite + Plotly dashboard
├── notebooks/                 # EDA notebook backed by the canonical modules
├── scripts/                   # Reproducible CLI pipelines (EDA, ML, inventory, MLOps)
├── src/
│   ├── analytics/             # Sales, customers, supply chain, inventory, synthetic stock
│   ├── api/                   # FastAPI app · routers · services · repositories · schemas
│   ├── config/                # Typed pydantic-settings loader
│   ├── data_engineering/      # Transformers, validators, calendar builder, COPY loader
│   ├── db/                    # SQLAlchemy 2.0 models & session management
│   └── ml/
│       ├── forecasting/       # Baselines, tree models, PatchTST, evaluation, features
│       ├── anomaly/           # Demand / order / inventory detectors
│       └── mlops/             # MLflow tracking & registry, monitoring (PSI, WAPE)
├── tests/                     # Unit, leakage, analytics, MLOps & API-contract tests
├── pyproject.toml             # Packaging, dependencies, Ruff & Pytest config
└── .env.example               # Environment template
```

**Stack:** Python · pandas · NumPy · scikit-learn · statsmodels · XGBoost · TensorFlow/Keras · SQLAlchemy 2.0 · psycopg3 · FastAPI · Pydantic v2 · MLflow · React 18 · TypeScript · Vite · Plotly · PostgreSQL 16 · Docker · GitHub Actions

---

## ✅ Testing & Quality

```bash
ruff check src tests scripts       # lint
pytest -v                          # full suite (46 tests across 10 modules)

cd frontend
npm run typecheck && npm run build # TypeScript + production bundle
```

The CI pipeline (`.github/workflows/ci.yml`) runs on every push and PR to `main`: Ruff, PostgreSQL schema initialization, the self-contained data-engineering / forecasting / PatchTST / MLOps / API-contract tests, and the frontend typecheck and build. Tests that need the full dataset are intended to be run locally.

---

## 🧭 Limitations & Honest Caveats

- **Inventory stock is simulated.** Olist has no warehouse ledger or purchase orders. On-hand stock and POs are generated in isolated `synthetic_*` tables (DB `CHECK` constraint: `data_source_type = 'synthetic_simulation'`), tagged in every payload and UI badge. Treat inventory recommendations as a *methodology demonstration*, not real operational guidance.
- **No predictive CLV.** With a 3.03% repeat rate, BG/NBD-style models would be uncalibrated, so the platform reports observed spend and exposes `is_predictive_clv_supported = false`.
- **No ground-truth anomaly labels.** All alerts are `investigation_trigger`s that need human or business-rule triage.
- **PatchTST is univariate.** It does not ingest known-future holiday flags (e.g. Black Friday), and daily category demand remains noisy.
- **Uneven interval calibration.** 90% prediction intervals are well calibrated at category level (PICP ≈ 89.4% for PatchTST) but under-cover on `ALL_MARKETPLACE`.
- **Forecasting is category-level.** SKU forecasts are derived by share disaggregation because most SKUs are too sparse to model directly.

---

## 📚 Documentation

The [`docs/`](docs/) folder is the project's single source of truth ([index](docs/README.md)):

| # | Document | # | Document |
| :-: | :--- | :-: | :--- |
| 01 | Product Requirements | 10 | Customer Analytics Report |
| 02 | Business Use Cases & KPIs | 11 | Demand Forecasting Baselines |
| 03 | System Architecture | 12 | PatchTST Attention Forecasting |
| 04 | Data Requirements | 13 | Inventory & Supply Chain |
| 05 | Dataset Selection | 14 | Anomaly Detection & False Positives |
| 06 | Data Dictionary | 15 | MLOps & Operations |
| 07 | ER Diagram | 16 | Design Decisions & Interview Guide |
| 08 | Data Quality Report | 17 | Demo Scenarios & Verification |
| 09 | EDA & Business Analytics | 18 | Technical Presentation Outline |

A good reading order for a first review: **03 → 16 → 12 → 13 → 17**.

---

## 🗺️ Possible Next Steps

- Add price, promotion, and holiday covariates to a multivariate forecaster once a dataset provides them
- Conformal or quantile-regression intervals to improve aggregate-series coverage
- Scheduled retraining and monitoring jobs with alert delivery
- Authentication and role-based access on the API
- Replace the synthetic ledger with a real WMS/ERP feed

---

## 📄 License

Released under the [MIT License](LICENSE) © 2026 Rasool Rajabi.

Data: [Olist Brazilian E-Commerce Public Dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) — subject to its own license on Kaggle.

<div align="center">

*Built to show the difference between a model that predicts and a system that decides.*

</div>
