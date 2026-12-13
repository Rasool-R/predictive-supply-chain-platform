# Predictive Intelligence & Supply Chain Analytics Platform

An end-to-end, production-structured **Business Analytics, Demand Forecasting, Inventory Optimization, and Anomaly Monitoring** platform built on the Brazilian Olist E-Commerce dataset.

The platform strictly separates **observed historical metrics** (`observed`), **machine learning predictions & investigation triggers** (`predicted`), and **explainable operational actions** (`recommendation`), with explicit provenance tracking between real marketplace records (`observed_real`) and isolated warehouse simulations (`synthetic_simulation`).

---

## Key Capabilities

1. **Reproducible Relational Data Engineering (PostgreSQL 16 + SQLAlchemy 2.0)**
   - Normalized 12-table schema (`10` observed/reference tables + `2` isolated `synthetic_*` tables).
   - Automated pre-load validation suite (22 PK, FK, domain, and calendar coverage checks) and atomic `psycopg3` native `COPY` loading (~20s for >1.5M raw source rows).
2. **SQL-Backed Descriptive & Customer Analytics**
   - Sales KPIs, multi-granularity trends, day-of-week/holiday seasonality, Pareto category & SKU rankings, and regional fulfillment performance.
   - Persistent `customer_unique_id` RFM segmentation, K-Means / Ward Hierarchical / DBSCAN clustering benchmarks, monthly cohort retention matrix, and an explicit **CLV feasibility guardrail**.
3. **Multi-Horizon Demand Forecasting (Statistical + Tree + Attention Deep Learning)**
   - Chronological 4-fold walk-forward validation (`horizon = 28 days`, `14-day step`) with zero future target leakage.
   - Benchmarks Naive, Seasonal Naive, Moving Average, Holt-Winters Exponential Smoothing, Random Forest, XGBoost, and a custom **TensorFlow/Keras PatchTST** architecture with **Reversible Instance Normalization (RevIN)** and empirical 90% prediction intervals.
4. **Inventory & Supply Chain Intelligence**
   - Real supplier reliability scoring (On-Time Delivery rate, mean & std lead time, risk tiers).
   - Isolated, seeded synthetic stock ledger (`synthetic_inventory_snapshots`, `synthetic_purchase_orders`) driving transparent Safety Stock, Reorder Point (ROP), Days of Supply, and auditable `REORDER` / `HOLD` / `REDUCE_ORDER` payloads.
5. **Unsupervised Anomaly Monitoring**
   - Causal rolling Median/MAD Z-score + IQR detector for daily demand shifts (mitigating Black Friday variance masking) with known-holiday false-positive sensitivity evaluation.
   - Multivariate **Isolation Forest** for abnormal order patterns and robust MAD Z-scores for abrupt stock movements—surfaced strictly as `investigation_trigger` alerts.
6. **Full-Stack Delivery & MLOps**
   - Versioned **FastAPI** backend (`Router -> Service -> Repository`) with Pydantic v2 contracts, structured request latency headers (`X-Process-Time-Ms`), and OpenAPI docs.
   - **React + TypeScript + Vite + Plotly** interactive dashboard with 8 analytical views.
   - **MLflow** experiment tracking (SHA-256 dataset fingerprinting + artifact logging), operational drift/degradation monitoring (PSI + fold WAPE), **Docker Compose** full-stack deployment, and **GitHub Actions CI**.

---

## Verified Empirical Highlights (`2017-01-01` to `2018-08-31`)

### Observed Business & Customer Baseline
| Metric | Verified Value |
| :--- | ---: |
| Net Revenue (BRL) | `13,449,529.68` |
| Gross Order Value / GMV (BRL) | `15,683,706.74` |
| Valid Orders / Units Sold | `97,905` / `111,752` |
| Average Order Value (AOV, BRL) | `137.37` |
| Unique Active Customers | `94,703` |
| Repeat Purchase Rate ($\ge 2$ orders) | `3.03%` (`2,874` customers) |
| Predictive CLV Supported | `False` (observed Monetary reported instead) |
| Active SKUs / Median Active Days per SKU | `32,578` / `1.0` day (justifies category-level ML forecasting) |

### Walk-Forward Demand Forecasting Benchmark (12 Top Categories, 28d Horizon)
Tracked in MLflow under dataset SHA-256 `7645784af9c2ea32` (`7,904` daily panel rows):

| Rank | Model | Category WAPE (%) | Notes |
| :---: | :--- | ---: | :--- |
| 1 | **PatchTST (TF/Keras + RevIN)** | **38.16%** | Best overall category accuracy; direct 28d horizon head |
| 2 | `ExponentialSmoothing_7d` | 40.72% | Strong statistical baseline (`MAE 5.68`, `MASE 1.13`) |
| 3 | `XGBoost` | 41.43% | Global causal lag/rolling + calendar covariates (`MAE 5.78`) |
| 4 | `RandomForest` | 42.16% | Global tree ensemble (`MAE 5.88`, `MASE 1.18`) |
| 5 | `MovingAverage_14d` | 44.66% | Trailing 14-day mean (`MAE 6.23`) |
| 6 | `SeasonalNaive_7d` | 47.14% | Weekly seasonal carry-forward (`MAE 6.58`) |
| 7 | `Naive` | 53.27% | Last-value carry-forward (`MAE 7.43`) |

---

## System Architecture

### End-to-End Platform Architecture

```mermaid
flowchart TB
    subgraph Ingestion["1. Data Engineering Layer"]
        CSV["Raw Olist CSVs (9 files)"]
        ETL["Validation (22 Checks) & psycopg3 COPY Pipeline"]
        CSV --> ETL
    end

    subgraph Storage["2. Canonical Relational Store (PostgreSQL 16)"]
        RealDB[("10 Observed & Reference Tables<br/>(orders, customers, products, sellers, calendar)")]
        SynthDB[("2 Isolated Synthetic Tables<br/>(synthetic_inventory_snapshots, synthetic_purchase_orders)")]
        ETL --> RealDB
        RealDB -. "Seeded Simulation" .-> SynthDB
    end

    subgraph AnalyticsML["3. Analytics, ML & MLOps Layer"]
        SQLMod["SQL Analytics Modules<br/>(Sales, RFM/Cohorts, Supplier OTD)"]
        Forecast["Demand Forecasting<br/>(Baselines, XGBoost, PatchTST + RevIN)"]
        InvAnom["Inventory Engine & Anomaly Detection<br/>(Safety Stock/ROP, MAD/IQR, Isolation Forest)"]
        MLflow["MLflow Tracking & Model Registry<br/>(supply_chain_demand_forecaster@champion)"]
        Monitor["Production Monitoring<br/>(Data Quality, PSI Drift, WAPE Degradation)"]

        RealDB --> SQLMod
        RealDB --> Forecast
        RealDB --> InvAnom
        SynthDB --> InvAnom
        Forecast --> InvAnom
        Forecast --> MLflow
        Forecast --> Monitor
    end

    subgraph Serving["4. Serving & Presentation Layer"]
        Artifacts[("Read-Only ML & Monitoring Artifacts<br/>(Parquet / JSON)")]
        API["FastAPI REST Backend (/api/v1/*)<br/>Router → Service → Repository"]
        UI["React + TypeScript + Plotly Dashboard<br/>(8 Interactive Views)"]

        Forecast --> Artifacts
        InvAnom --> Artifacts
        Monitor --> Artifacts
        SQLMod --> API
        Artifacts --> API
        API --> UI
    end
```

### Analytical Separation & Data Governance Flow

```mermaid
flowchart LR
    Obs["Observed Real Data<br/>(PostgreSQL Olist Tables)"] --> Desc["Descriptive Layer<br/>badge: observed<br/>Sales, RFM, Cohorts, Supplier OTD"]
    Obs --> Pred["Predictive Layer<br/>badge: predicted<br/>PatchTST/XGBoost + Anomaly Triggers"]
    Synth["Synthetic Stock Layer<br/>(synthetic_* tables)"] --> Rec["Decision Layer<br/>badge: recommendation<br/>Safety Stock, ROP, REORDER/HOLD/REDUCE"]
    Pred --> Rec
    Obs --> Rec
```
---

## Repository Structure

```text
├── .github/workflows/ci.yml       # GitHub Actions CI (Ruff, Pytest, Postgres, Vite build)
├── docker/                        # Backend & Frontend Dockerfiles + Nginx reverse proxy
├── docker-compose.yml             # Full local stack: postgres, mlflow, backend, frontend
├── docs/                          # 17 architecture, data, ML, MLOps & demo reports
├── frontend/                      # React 18 + TypeScript + Vite + Plotly dashboard
├── notebooks/                     # Interactive EDA notebook backed by canonical modules
├── scripts/                       # Reproducible CLI pipelines (ETL, EDA, ML, MLOps)
├── src/
│   ├── analytics/                 # Sales, customers, supply chain, inventory, synthetic stock
│   ├── api/                       # FastAPI main app, routers, services, repositories, schemas
│   ├── config/                    # Typed pydantic-settings environment loader
│   ├── data_engineering/          # Cleaning, calendar dimension, validators, COPY loader
│   ├── db/                        # SQLAlchemy 2.0 canonical models & session management
│   └── ml/                        # Forecasting (baselines, XGBoost, PatchTST), anomaly, MLOps
├── tests/                         # Unit, leakage, analytics, MLOps, and API contract tests
├── .env.example                   # Environment template (secrets never committed)
└── pyproject.toml                 # Python package metadata, dependencies, Ruff & Pytest config
```

---

## Quickstart

### Prerequisites
- Python $\ge 3.10$, Node.js $\ge 20$, Docker & Docker Compose
- Download the [Olist Brazilian E-Commerce dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) (9 CSV files) and extract into `data/raw/olist/`.

### 1. Local Development Setup

```powershell
# 1. Environment & Python dependencies
python -m venv .venv
.\.venv\Scripts\Activate.ps1
Copy-Item .env.example .env
pip install -e ".[dev]"

# 2. Start PostgreSQL and initialize canonical schema
docker compose up -d postgres
python -m src.db.init_db

# 3. Run reproducible data, analytics, forecasting, inventory, anomaly, and MLOps pipelines
python -m src.data_engineering.pipeline
python scripts/generate_eda_report.py
python scripts/generate_customer_report.py
python scripts/run_demand_forecasting.py
python scripts/run_attention_forecasting.py
python scripts/run_inventory_supply_chain.py
python scripts/run_anomaly_detection.py
python scripts/run_mlops_pipeline.py
```

### 2. Run Backend, Frontend, and MLflow Locally

```powershell
# Terminal 1 — FastAPI Backend (Swagger UI at http://localhost:8000/docs)
.\.venv\Scripts\Activate.ps1
uvicorn src.api.main:app --reload --port 8000

# Terminal 2 — React Dashboard (http://localhost:5173)
cd frontend
npm install
npm run dev

# Terminal 3 (Optional) — MLflow UI (http://localhost:5000)
.\.venv\Scripts\Activate.ps1
mlflow ui --backend-store-uri sqlite:///mlruns/mlflow.db --port 5000
```

### 3. Full Containerized Stack (Docker Compose)

After running the data/ML pipelines once (so `data/processed/`, `models/`, and PostgreSQL are populated):

```powershell
docker compose up --build -d
docker compose ps
```
- **Dashboard:** `http://localhost:3000`
- **API & Swagger Docs:** `http://localhost:8000/docs`
- **MLflow UI:** `http://localhost:5000`

---

## REST API Catalog (`/api/v1`)

| Domain | Endpoints |
| :--- | :--- |
| **System & Executive** | `GET /health`, `GET /api/v1/overview` |
| **Sales Analytics** | `GET /api/v1/sales/overview`, `/trends`, `/seasonality`, `/categories`, `/products`, `/regions` |
| **Customer Analytics** | `GET /api/v1/customers/metrics`, `/segments`, `/cohorts`, `/retention` |
| **Demand Forecasting** | `GET /api/v1/forecasts`, `/models`, `/evaluation`, `/{product_id}` |
| **Inventory Management** | `GET /api/v1/inventory/overview`, `/risks`, `/recommendations`, `/{product_id}` |
| **Supply Chain Analytics** | `GET /api/v1/suppliers`, `/suppliers/performance`, `/supply-chain/risks` |
| **Anomaly Monitoring** | `GET /api/v1/anomalies/summary`, `GET /api/v1/anomalies` |

---

## Testing & Quality Gates

```powershell
# Backend linting & full automated test suite
ruff check src tests scripts
pytest -v

# Frontend TypeScript check & production build
cd frontend
npm run typecheck
npm run build
```

---

## Documented Limitations & Data Governance

- **No Native Warehouse Stock Ledger:** Olist does not provide inventory snapshots or supplier POs. Inventory stock levels are generated inside strictly isolated `synthetic_*` PostgreSQL tables, tagged `synthetic_simulation`, and surfaced with explicit provenance badges in both API payloads and UI views.
- **No Predictive CLV:** Observed repeat purchase rate is `3.03%`, making probabilistic CLV (e.g., BG/NBD) statistically invalid; the platform enforces a guardrail and reports observed cumulative spend instead.
- **No Ground-Truth Fraud/Incident Labels:** All anomaly alerts carry `status = "investigation_trigger"` and require operational triage rather than automated punitive action.

For full architecture, KPI formulas, ML evaluation, and design trade-offs, see [`docs/README.md`](docs/README.md).