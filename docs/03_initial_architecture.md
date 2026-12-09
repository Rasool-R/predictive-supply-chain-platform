# System Architecture & Technical Design

---

## 1. Architectural Style

The platform follows a **Modular Monolith** architecture with strict **Separation of Concerns**. Rather than introducing premature microservices or multiple database engines, all domain capabilities live within well-defined, loosely coupled Python modules backed by a single relational database (**PostgreSQL**) and exposed through a versioned **FastAPI** service consumed by a **React/TypeScript** frontend.

This design balances maintainability, testability, and local reproducibility while preserving clean boundaries if individual modules later require independent scaling.

---

## 2. High-Level System Diagram

```text
+-----------------------------------------------------------------------+
|                    Presentation Layer (Frontend)                      |
|           React + TypeScript + Plotly Interactive Dashboards          |
+-----------------------------------+-----------------------------------+
                                    | HTTPS / REST JSON (OpenAPI)
+-----------------------------------v-----------------------------------+
|                   Application Layer (Backend API)                     |
|      FastAPI -> Routers -> Pydantic Schemas -> Services -> Repos      |
+-----------------+-------------------------------------+---------------+
                  |                                     |
+-----------------v-----------------+ +-----------------v---------------+
|   Analytics & Decision Engine     | |       ML & Forecasting Core     |
| - SQL Sales & Cohort Aggregations | | - Feature Engineering Pipeline  |
| - RFM & Unsupervised Clustering   | | - Baselines & XGBoost           |
| - Inventory & Supply Chain Rules  | | - PatchTST (TF/Keras)           |
| - Explainable Recommendation Log  | | - Anomaly Detection             |
+-----------------+-----------------+ +--------+----------------+-------+
                  |                            |                |
                  |         +------------------+                |
                  |         |                                   |
+-----------------v---------v-------+           +---------------v-------+
|    Data Storage Layer (RDBMS)     |           |    MLOps & Tracking   |
|  PostgreSQL (Normalized Schema)   |           |  MLflow (Experiments, |
|  PKs, FKs, Constraints & Indexes  |           |  Metrics & Registry)  |
+-----------------^-----------------+           +-----------------------+
                  |
+-----------------+-----------------+
|   Data Ingestion & Quality Layer  |
|  Cleaning, Validation & QA Suite  |
+-----------------------------------+
```

## 3. Repository & Module Structure
predictive-supply-chain-platform/
├── docs/                       # Product, KPI, architecture, and data contracts
├── data/                       # Local git-ignored raw, interim, and processed data
├── notebooks/                  # Exploratory data analysis and prototyping notebooks
├── src/
│   ├── config/                 # Environment-based settings and constants
│   ├── data_engineering/       # Ingestion, cleaning, validation, and DB loaders
│   ├── db/                     # SQLAlchemy models, session management, migrations
│   ├── analytics/              # Sales, customer (RFM/cohorts), inventory & supplier logic
│   ├── ml/                     # Feature engineering, forecasting, clustering, anomaly pipelines
│   └── api/                    # FastAPI app, versioned routers, schemas, services, repos
├── frontend/                   # React + TypeScript + Plotly dashboard application
├── tests/                      # Unit, integration, data quality, and API test suites
├── docker/                     # Dockerfiles and runtime configuration
├── docker-compose.yml          # Local multi-container stack (API, DB, MLflow, Frontend)
└── .github/workflows/          # CI pipelines (linting, type checking, automated tests)

4. Technology Stack & Engineering RationaleLayerTechnologyRole & JustificationData ProcessingPython, Pandas, NumPy, SQLReproducible tabular transformations, validation, and vectorized feature engineering.Primary DatabasePostgreSQL, SQLAlchemyACID-compliant relational storage enforcing referential integrity (primary/foreign keys, constraints, indexes).Analytics & Classical MLScikit-learn, Statsmodels, XGBoostClustering, anomaly detection (Isolation Forest), statistical forecasting baselines, and gradient-boosted tabular forecasting.Deep Learning (Forecasting)TensorFlow / KerasAttention-based time-series modeling (PatchTST, and TFT only if data/covariates justify it). Recurrent architectures (LSTM/GRU) are excluded.Experiment TrackingMLflowReproducible tracking of dataset versions, parameters, metrics, artifacts, and registered models.Backend APIFastAPI, Pydantic, UvicornTyped, versioned REST endpoints with strict input validation, dependency injection, and OpenAPI docs.FrontendReact, TypeScript, PlotlyComponent-based interactive dashboards with typed API clients and rich time-series/heatmap visuals.Quality & TestingPytest, FastAPI TestClient, RuffAutomated validation of data pipelines, leakage checks, business formulas, and API contracts.Deployment & CIDocker, Docker Compose, GitHub ActionsPortable local container orchestration and automated continuous integration without premature Kubernetes overhead.

## 4. Technology Stack & Engineering Rationale

| Layer | Technology | Role & Justification |
| :--- | :--- | :--- |
| **Data Processing** | Python, Pandas, NumPy, SQL | Reproducible tabular transformations, validation, and vectorized feature engineering. |
| **Primary Database** | PostgreSQL, SQLAlchemy | ACID-compliant relational storage enforcing referential integrity (primary/foreign keys, constraints, indexes). |
| **Analytics & Classical ML** | Scikit-learn, Statsmodels, XGBoost | Clustering, anomaly detection (Isolation Forest), statistical forecasting baselines, and gradient-boosted tabular forecasting. |
| **Deep Learning (Forecasting)** | TensorFlow / Keras | Attention-based time-series modeling (PatchTST, and TFT only if data/covariates justify it). Recurrent architectures (LSTM/GRU) are excluded. |
| **Experiment Tracking** | MLflow | Reproducible tracking of dataset versions, parameters, metrics, artifacts, and registered models. |
| **Backend API** | FastAPI, Pydantic, Uvicorn | Typed, versioned REST endpoints with strict input validation, dependency injection, and OpenAPI docs. |
| **Frontend** | React, TypeScript, Plotly | Component-based interactive dashboards with typed API clients and rich time-series/heatmap visuals. |
| **Quality & Testing** | Pytest, FastAPI TestClient, Ruff | Automated validation of data pipelines, leakage checks, business formulas, and API contracts. |
| **Deployment & CI** | Docker, Docker Compose, GitHub Actions | Portable local container orchestration and automated continuous integration without premature Kubernetes overhead. |

---

## 5. Component Boundaries & Data Flow

### A. Data Ingestion & Storage
- Raw files are ingested through deterministic validation and cleaning pipelines before loading into normalized PostgreSQL tables.
- Automated data quality checks verify schema types, null constraints, duplicate keys, outlier flags, and referential integrity prior to downstream consumption.

### B. Analytics & Decision Engine
- **Descriptive Analytics** executes parameterized SQL queries and deterministic aggregations directly against PostgreSQL.
- **Inventory & Supply Chain Intelligence** consumes demand forecasts alongside current stock, incoming orders, and supplier lead times to compute Safety Stock, Reorder Points, and risk indicators using transparent business formulas.

### C. Machine Learning & Forecasting Pipelines
- Training and inference workflows are strictly decoupled.
- Feature engineering, chronological splitting, walk-forward validation, training, and evaluation run as offline reproducible pipelines logged in MLflow.
- Production inference loads versioned model artifacts from the registry/artifact store; synchronous API endpoints do not trigger model training.

### D. Backend API Surface (`/api/v1`)
API boundaries follow domain-oriented REST groups (refined as needed to match final entity coverage):
- **Sales:** `/api/v1/sales/overview`, `/trends`, `/products`, `/categories`
- **Customers:** `/api/v1/customers/segments`, `/cohorts`, `/retention`, `/metrics`
- **Forecasting:** `/api/v1/forecasts`, `/forecasts/{product_id}`, `/forecasts/models`, `/forecasts/evaluation`
- **Inventory:** `/api/v1/inventory/overview`, `/{product_id}`, `/risks`, `/recommendations`
- **Supply Chain:** `/api/v1/suppliers`, `/suppliers/performance`, `/supply-chain/risks`
- **Anomalies:** `/api/v1/anomalies`

Layering inside `src/api/`:
1. **Routers:** HTTP routing, query parsing, pagination, response serialization (zero business logic).
2. **Services:** Orchestration of analytics, forecasting inference, and business rules.
3. **Repositories:** Encapsulated SQLAlchemy database access and transaction management.

### E. Frontend Dashboard Sections
1. Executive Overview
2. Sales Analytics
3. Customer Analytics
4. Demand Forecasting
5. Inventory Management
6. Supply Chain Analytics
7. Anomaly Monitoring
8. Model Performance

---

## 6. Architectural Guardrails, Security & Reliability

- **Configuration & Secrets:** All credentials, database URLs, and runtime flags are loaded via environment variables (`.env` excluded from Git; `.env.example` tracked).
- **Input & Query Safety:** Strict Pydantic schema validation on all inputs and parameterized SQLAlchemy queries to prevent SQL injection.
- **Temporal Leakage Protection:** Forecasting pipelines enforce strict chronological boundaries for feature scaling, lag generation, and validation splits.
- **Observability:** Structured application logging, explicit API error schemas, and monitoring hooks for data quality, missing feature rates, prediction latency, forecast error over time, and data drift.
- **Anti-Overengineering Policy:** Avoid unnecessary microservices, duplicate data-cleaning logic across modules, hardcoded business thresholds, or unjustified deep learning complexity.