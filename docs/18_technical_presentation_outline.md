# Technical Presentation Outline (10 Slides)
## Predictive Intelligence & Supply Chain Analytics Platform

**Target Audience:** Hiring Managers, Senior ML/Data Engineers, Technical Interview Panels  
**Recommended Duration:** 12–15 minutes (+ 5 minutes live demo & Q&A)

---

### Slide 1: Title & Core Value Proposition
- **Headline:** Turning Raw E-Commerce Operations into Explainable Supply Chain Decisions
- **Key Message:** An end-to-end platform uniting relational data engineering, SQL business analytics, attention-based demand forecasting, inventory optimization, anomaly monitoring, and MLOps—built on strict analytical governance.
- **Visual:** High-level system architecture diagram (Mermaid export).
- **Speaker Note:** Emphasize that this is a coherent decision-support system rather than disconnected notebooks.

---

### Slide 2: Business Problem & Dataset Reality Audit
- **Headline:** Designing Around Real Data Constraints, Not Assumptions
- **Dataset:** Brazilian Olist E-Commerce (`2017-01-01` to `2018-08-31`; `97,905` valid orders; `13.45M BRL` net revenue).
- **Three Empirical Constraints Discovered Early:**
  1. **SKU Sparsity:** `32,578` active SKUs with a median of **1.0 active selling day** per SKU.
  2. **Low Repeat Rate:** Only **3.03%** (`2,874 / 94,703`) repeat customers.
  3. **Missing Warehouse Ledger:** Real orders and delivery lead times exist, but no stock-on-hand or PO tables.
- **Speaker Note:** Highlight how auditing data before modeling drove every downstream architectural choice.

---

### Slide 3: Canonical Data Engineering Architecture
- **Headline:** Normalized 12-Table PostgreSQL Schema with Strict Provenance Isolation
- **Highlights:**
  - `10` observed/reference tables + `2` isolated `synthetic_*` tables protected by `CHECK (data_source_type = 'synthetic_simulation')`.
  - Pre-load automated validation suite (`22` PK, FK, domain, and calendar checks).
  - Atomic `psycopg3` native `COPY` loading (~20 seconds for >1.5M raw source rows).
- **Visual:** Entity-Relationship Diagram highlighting the boundary between real and synthetic tables.

---

### Slide 4: Descriptive & Customer Analytics (Knowing When NOT to Use ML)
- **Headline:** SQL-First Business Intelligence & The CLV Guardrail
- **Sales Analytics:** Multi-granularity trends, day-of-week/holiday seasonality, Pareto category concentration, and Brazilian state fulfillment breakdown—computed directly in SQL.
- **Customer Analytics:**
  - Persistent `customer_unique_id` RFM segmentation + monthly cohort retention heatmap.
  - Unsupervised clustering benchmark (`K-Means`, `Ward Hierarchical`, `DBSCAN`) evaluated via Silhouette, Davies-Bouldin, and ARI stability.
  - **Governance Guardrail:** Explicitly rejects probabilistic CLV (`is_predictive_clv_supported = false`) due to `3.03%` repeat rate and reports observed cumulative spend instead.

---

### Slide 5: Demand Forecasting Methodology & Leakage Prevention
- **Headline:** Multi-Horizon Forecasting Without Future Information Leakage
- **Design Choices:**
  - Category-level global modeling (top 12 dense categories + `ALL_MARKETPLACE`) with 90-day SKU-share disaggregation for inventory planning.
  - Chronological 4-fold walk-forward validation (`horizon = 28d`, `14d` step).
  - Strictly causal lags (`1..28d`) and rolling statistics shifted by `>= 1` day, verified by automated leakage unit tests.
- **Metrics:** WAPE, MASE, MAE, RMSE, Forecast Bias (%), and 90% empirical Prediction Interval Coverage (PICP).

---

### Slide 6: Attention Deep Learning (PatchTST + RevIN) vs. Baselines & XGBoost
- **Headline:** Measuring Real Value from Transformer Time-Series Modeling
- **Why PatchTST (TensorFlow/Keras) Over LSTM/GRU and TFT:**
  - Patching (`L=56, P=8, S=4` → `13` tokens) captures local weekly retail patterns without recurrent bottlenecks.
  - **RevIN** normalizes window scale per series and restores it at output, handling multi-scale series cleanly.
  - Direct 28-day horizon output avoids recursive error accumulation; TFT intentionally excluded due to missing dynamic price/promo covariates.
- **Walk-Forward Benchmark (12 Categories, 28d Horizon, SHA-256 `7645784af9c2ea32`):**
  - **PatchTST (Champion): `38.16%` WAPE**
  - `ExponentialSmoothing_7d`: `40.72%` | `XGBoost`: `41.43%` | `RandomForest`: `42.16%` | `Naive`: `53.27%`

---

### Slide 7: Explainable Inventory & Supply Chain Intelligence
- **Headline:** Combining Real Forecasts, Real Supplier Reliability, and Transparent Business Rules
- **Real Supplier Layer:** On-Time Delivery (OTD) rate, mean/std delivery lead time, and supplier risk tiering from observed Olist deliveries.
- **Explainable 6-Step Replenishment Pipeline:**
  - Demand forecast + net inventory position (`on_hand + incoming - reserved`) + observed supplier lead-time mean/variance → analytical **Safety Stock** and **Reorder Point (ROP)** → `REORDER` / `HOLD` / `REDUCE_ORDER`.
- **Visual:** Screenshot of the Inventory Management audit card showing exact formula inputs and the `Synthetic Simulation` provenance badge.

---

### Slide 8: Unsupervised Anomaly Monitoring & False-Positive Governance
- **Headline:** Investigation Triggers, Not Automated Fraud Claims
- **Three Operational Detectors:**
  1. **Demand Shifts:** Causal Rolling **Median / MAD + IQR** (replacing mean/std to eliminate Black Friday variance masking) with holiday false-positive sensitivity analysis.
  2. **Abnormal Orders:** Multivariate **Isolation Forest** on real order features.
  3. **Stock Movements:** Robust MAD Z-scores on abrupt depletions and replenishment jumps.
- **Governance:** Every alert carries `status = "investigation_trigger"`, provenance tags, and plain-English explanations.

---

### Slide 9: Full-Stack Architecture, MLOps & Production Hardening
- **Headline:** Reproducible Experiments, Registry Versioning, Monitoring, and CI
- **Application Stack:**
  - **FastAPI** (`Router → Service → Repository`), Pydantic v2 contracts, read-only inference serving, `X-Process-Time-Ms` latency telemetry.
  - **React + TypeScript + Plotly** 8-view dashboard separating `observed`, `predicted`, and `recommendation` badges.
- **MLOps Pipeline:**
  - **MLflow** tracks all 7 models, dataset SHA-256 fingerprints, and registers `PatchTST` as `supply_chain_demand_forecaster@champion`.
  - Automated monitoring (`GET /api/v1/monitoring/status`) tracks Input Data Quality, **PSI Drift**, Fold WAPE Degradation, and Latency.
  - Reproducible **Docker Compose** stack + **GitHub Actions CI** (Ruff, Pytest, PostgreSQL schema check, TypeScript/Vite build).

---

### Slide 10: Live Demo Flow & Key Trade-Offs (Q&A Anchor)
- **5-Minute Live Demo Sequence:**
  1. **Executive Overview** → Governance separation banner & cross-domain KPIs.
  2. **Demand Forecasting & Model Performance** → PatchTST (`38.16%`) vs. XGBoost, 90% intervals, and live MLflow Registry + PSI Drift card.
  3. **Inventory Management** → Click a `HIGH` stockout-risk SKU to inspect the explainable ROP/Safety Stock audit trace.
  4. **MLflow UI & Swagger Docs** → Show `@champion` model version and OpenAPI contracts.
- **Closing Engineering Principle:** Prefer simple SQL/rules where deterministic logic suffices; deploy deep learning only where walk-forward benchmarks prove measurable gain.