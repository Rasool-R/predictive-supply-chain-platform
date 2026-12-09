# Product Requirements Document (PRD)
## Predictive Intelligence & Supply Chain Analytics Platform

---

## 1. Executive Summary & Business Problem

E-commerce and retail operations generate continuous streams of transactional, customer, product, and fulfillment data, yet operational decisions are frequently made using fragmented spreadsheets or disconnected models. This creates two costly operational failure modes:

- **Stockouts:** Lost revenue, degraded customer trust, and customer churn caused by underestimating demand or ignoring supplier delivery delays.
- **Overstocking:** Locked working capital, elevated holding costs, and markdown losses caused by over-ordering slow-moving or declining products.

The **Predictive Intelligence & Supply Chain Analytics Platform** unifies descriptive analytics, validated demand forecasting, unsupervised anomaly detection, and rule-based inventory intelligence into a single coherent architecture backed by consistent data definitions.

---

## 2. Core Product Principles

1. **Strict Separation of Analytical Layers:**
   - **Descriptive Analytics** reports verified historical facts computed via SQL and statistical aggregation.
   - **Predictive Outputs** represent statistical estimates with quantified error and uncertainty—never presented as guaranteed business facts.
   - **Decision Support Recommendations** combine forecasts with explicit, auditable business rules rather than opaque black-box heuristics.
2. **Evidence-Driven Modeling:** Statistical baselines and gradient-boosted tabular models must be benchmarked fairly against attention-based deep learning architectures. Added complexity is accepted only when it delivers measurable value.
3. **Data Honesty:** Missing operational entities (such as historical daily inventory snapshots or supplier purchase orders, where absent in source datasets) must be explicitly documented. Any synthetic demonstration layer must be isolated and clearly labeled.
4. **Explainability & Traceability:** Every inventory risk alert and purchasing recommendation must expose its underlying inputs, formulas, and assumptions.

---

## 3. Target Users & Personas

| Persona | Primary Goals | Key Platform Sections |
| :--- | :--- | :--- |
| **Executive / Business Owner** | Monitor overall revenue health, category growth, customer retention, and top operational risks at a glance. | Executive Overview, Sales Analytics |
| **Inventory & Supply Chain Manager** | Prevent stockouts and overstock, set defensible reorder points and safety stock, and evaluate supplier reliability. | Inventory Management, Supply Chain Analytics, Demand Forecasting |
| **Demand Planner / Data Analyst** | Inspect historical demand patterns, compare forecasting models across horizons, investigate anomalies, and audit model error. | Demand Forecasting, Model Performance, Anomaly Monitoring |
| **CRM / Growth Manager** | Identify high-value customer segments, detect inactive or churning cohorts, and track repeat purchasing behavior. | Customer Analytics |

---

## 4. Functional Requirements

### FR-1: Sales Analytics
- Compute total revenue, order volume, unit volume, and Average Order Value (AOV).
- Analyze revenue trends across daily, weekly, and monthly granularities with period-over-period growth rates.
- Rank products and categories by revenue contribution and identify growing versus declining segments.
- Support geographical/regional performance breakdown where location data exists.
- Provide SQL-backed aggregation endpoints without applying ML where deterministic queries suffice.

### FR-2: Customer Behavior Analytics
- Compute Recency, Frequency, and Monetary (RFM) metrics per customer and assign interpretable segments.
- Perform unsupervised clustering (K-Means, Hierarchical Clustering, and DBSCAN where justified by data geometry) to uncover behavioral groups.
- Conduct cohort-based retention and repeat-purchase analysis.
- Identify high-value customers and accounts exhibiting declining activity.
- Estimate Customer Lifetime Value (CLV) **only** when historical repeat-purchase depth statistically supports it; clearly distinguish observed monetary value from forward-looking estimates.

### FR-3: Demand Forecasting
- Forecast demand at configurable granularities (daily, weekly, monthly) and aggregation levels (product and category) over multi-horizon windows.
- Implement and compare three model tiers on identical chronological evaluation splits:
  1. **Statistical Baselines:** Naive, Seasonal Naive, Moving Average, and Exponential Smoothing (where appropriate).
  2. **Feature-Based ML:** Random Forest and XGBoost with engineered calendar, lag, and rolling features.
  3. **Attention-Based Deep Learning:** PatchTST (and Temporal Fusion Transformer only if covariates and data scale justify it), implemented in TensorFlow/Keras unless a documented technical constraint requires an alternative.
- Incorporate static, historical, and known-future covariates (e.g., calendar/holiday indicators) where available.
- Support prediction intervals / uncertainty estimation where justified by residual behavior or model architecture.
- Expose historical-versus-predicted comparisons and model benchmark tables via API and UI.

### FR-4: Inventory & Supply Chain Intelligence
- Track inventory levels, inventory turnover, Days of Inventory Outstanding (DIO), and stockout/overstock risk states.
- Calculate explainable Safety Stock and Reorder Point (ROP) by integrating demand forecasts, demand variability, current stock, incoming orders, and supplier lead times.
- Evaluate supplier performance using On-Time Delivery (OTD) rate, delivery delay distribution, and lead-time variability (where supplier/delivery data exists).
- Generate traceable purchase planning recommendations detailing the exact data inputs and assumptions used.

### FR-5: Anomaly Detection
- Detect unusual sales spikes, unexpected demand drops, abnormal order patterns, and irregular inventory movements using statistical methods (e.g., rolling Z-score / IQR / seasonal residual thresholds) and unsupervised ML (Isolation Forest).
- Flag anomalies as **investigation triggers** rather than automatically labeling them as confirmed fraud or operational failures.

### FR-6: API, Dashboard & Experimentation Platform
- Expose clean, versioned REST APIs (`/api/v1/...`) with strict request/response schema validation, pagination, filtering, and OpenAPI documentation.
- Provide an interactive React/TypeScript web dashboard with date-range, category, and product filters, plus clear loading and error states.
- Track ML experiments, datasets, hyperparameters, evaluation metrics, and versioned model artifacts reproducibly via MLflow.

---

## 5. Non-Functional Requirements

| Category | Requirement |
| :--- | :--- |
| **Temporal Integrity** | All forecasting pipelines must enforce chronological splitting and walk-forward validation. Random splitting of time-dependent series and target/future leakage are strictly prohibited. |
| **Reproducibility** | Data preprocessing, feature engineering, model training, and evaluation must be deterministic and configuration-driven, with experiments logged in MLflow and runtime environments containerized via Docker Compose. |
| **Modularity & Maintainability** | Clear separation of concerns across data pipelines, analytics logic, ML workflows, FastAPI routers/services/repositories, and frontend components. No business logic in API route handlers; no model training inside synchronous inference requests. |
| **Testability** | Automated test suites (Pytest + FastAPI TestClient) covering data validation, temporal leakage prevention, inventory formula edge cases, inference contracts, and API endpoints. |
| **Security & Reliability** | Environment-based configuration, strict secret isolation (no credentials in Git), parameterized SQL queries via SQLAlchemy to prevent SQL injection, input validation via Pydantic, and structured logging. |
| **Data Transparency** | Real observations and synthetic demonstration records (if introduced for missing supply chain entities) must remain separated at the schema and API contract levels. |

---

## 6. Measurable Success Criteria

1. **Analytical Consistency:** Core sales and customer KPIs produced by SQL queries, backend API responses, and dashboard visualizations reconcile with zero rounding/definition discrepancy beyond standard floating-point tolerance.
2. **Forecasting Value Verification:** Selected production forecasting models demonstrably outperform the Seasonal Naive baseline on walk-forward validation across primary metrics (WAPE and MASE), with documented horizon-by-horizon error and forecast bias.
3. **Fair Model Benchmarking:** Comparative evaluation reports quantify accuracy, bias, training latency, and inference cost across Statistical Baselines, XGBoost, and PatchTST without assuming deep learning superiority.
4. **Clustering Validity:** Customer segments achieve acceptable internal cluster metrics (Silhouette Score, Davies-Bouldin Index), stability across resampling, and clear commercial interpretability.
5. **Recommendation Explainability:** Every inventory risk flag and reorder recommendation returned by the API includes full input provenance (forecasted demand, lead time, safety stock parameters, and data source classification: real vs. synthetic).
6. **Engineering Quality:** All automated unit, integration, and data-quality tests pass cleanly in CI, and the full stack boots reproducibly in a local Docker Compose environment.

---

## 7. Explicit Architectural Constraints & Out-of-Scope Boundaries

- **No Recurrent Forecasting Models:** LSTM and GRU architectures are explicitly excluded in favor of attention-based temporal models (PatchTST / TFT) benchmarked against statistical and tree-based methods.
- **No Unnecessary Infrastructure:** Kubernetes, distributed streaming clusters, microservices, and multi-database architectures are out of scope unless a concrete operational bottleneck justifies them.
- **No Unjustified Black-Box Rules:** Deterministic inventory formulas (turnover, DIO, ROP, safety stock) must remain explicit mathematical logic, not opaque ML classifiers.
- **No Silent Fabrication:** The system will not invent missing real-world records or claim reliable CLV / supplier analytics when underlying data coverage is insufficient.