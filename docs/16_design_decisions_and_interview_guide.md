# Architectural Design Decisions & Technical Interview Guide

This document summarizes the key engineering, statistical, and ML design trade-offs made throughout the platform, along with concise explanations suitable for technical reviews and engineering interviews.

---

## 1. Key Engineering & Modeling Decisions

### Decision 1: Category-Level ML Forecasting with SKU Share Disaggregation
- **Evidence:** Profiling `32,578` active SKUs showed a median of **1.0 active selling day per SKU**, with only `57` SKUs exceeding 100 units over 20 months. In contrast, `26` categories have $\ge 300$ active days and `22` exceed 1,000 units.
- **Decision:** Train global multi-horizon forecasting models (`XGBoost`, `PatchTST`) on the top 12 dense categories plus `ALL_MARKETPLACE`, then disaggregate category forecasts to individual SKUs via observed 90-day SKU share for inventory planning.
- **Trade-off:** Avoids training deep/tree models on intermittent zero-inflated SKU noise while still enabling SKU-level reorder point calculations.

### Decision 2: PatchTST (with RevIN) Over LSTM/GRU and Temporal Fusion Transformer (TFT)
- **Why PatchTST beat XGBoost and baselines (`38.16%` vs `41.43%` / `40.72%` WAPE):**
  - Patching (`L=56, P=8, S=4` $\rightarrow$ `13` tokens) captures local weekly retail structure directly without recurrent step-by-step bottlenecking.
  - **Reversible Instance Normalization (RevIN)** normalizes each lookback window independently and restores scale at the output, preventing scale-extrapolation bias across high-volume totals (`ALL_MARKETPLACE`) and smaller categories.
  - Direct multi-horizon projection (`Dense(28)`) avoids recursive error compounding over days 15–28.
- **Why TFT was intentionally excluded:** Olist lacks dynamic historical promotional flags, price-change logs, and stockout indicators. Without rich dynamic covariates, TFT adds substantial parameter complexity and overfitting risk without justifying gains.

### Decision 3: Rejecting Predictive CLV via an Automated Data Guardrail
- **Evidence:** Only `2,874` of `94,703` unique customers (`3.03%`) placed $\ge 2$ orders.
- **Decision:** Implementing probabilistic CLV (e.g., BG/NBD + Gamma-Gamma) when ~97% of customers have zero inter-purchase intervals produces uncalibrated, misleading projections. The platform exposes `is_predictive_clv_supported = false` in API and UI and reports observed cumulative spend (`Monetary`) alongside RFM and cohort retention.

### Decision 4: Strict Isolation of Synthetic Inventory Data
- **Problem:** Olist has real sales and real delivery lead times, but no warehouse stock ledger.
- **Decision:** Store simulated stock strictly in `synthetic_inventory_snapshots` and `synthetic_purchase_orders` with database `CHECK (data_source_type = 'synthetic_simulation')` constraints, and propagate `data_provenance` fields to every API response and frontend badge. Real tables remain untouched.

### Decision 5: Mitigating Variance Masking in Demand Anomaly Detection
- **Problem Identified in Testing:** Classic rolling mean/std Z-score suffered from the **masking effect**—a large Black Friday demand spike inflated trailing standard deviation for 28 days, hiding legitimate sudden drops occurring days later.
- **Fix:** Switched to causal **Rolling Median + MAD/IQR scale**, paired with a threshold sensitivity table measuring overlap with known Brazilian holidays and Black Friday windows (`known_calendar_event`) to quantify benign alert share.

### Decision 6: Layered FastAPI Architecture (`Router -> Service -> Repository`)
- **Structure:** Routers handle HTTP/Pydantic validation only; Services enforce business rules, date validation, and pagination; Repositories isolate PostgreSQL SQL queries (`DatabaseAnalyticsRepository`) from read-only offline ML artifacts (`MLArtifactRepository`).
- **Benefit:** Enables fast mocked unit tests in CI without needing full raw datasets, and keeps live API inference strictly read-only (no model training inside request handlers).

---

## 2. Technical Interview Q&A Preparation

### Q1: How did you guarantee zero data leakage in demand forecasting?
1. All splits are strictly chronological (`train <= cutoff < test`), evaluated across 4 rolling-origin walk-forward folds (`14-day` steps, `28-day` horizon).
2. All lag (`1, 2, 3, 7, 14, 21, 28`) and rolling statistics (`7, 14, 28`) are shifted by at least 1 day (`shift(1)`) per series.
3. PatchTST's internal early-stopping validation split uses a chronological tail cutoff rather than random window shuffling.
4. Automated unit tests (`test_causal_features_have_zero_future_target_leakage`) mutate future demand targets and assert that pre-cutoff feature matrices remain bit-for-bit identical.

### Q2: Why did you choose WAPE and MASE instead of MAPE?
Daily category demand can hit `0` units or very small integers, causing MAPE to divide by zero or explode on low-volume days. **WAPE** (`sum(|y - y_hat|) / sum(|y|)`) weights errors proportionally to actual volume, while **MASE** scales MAE against in-sample seasonal naive differences so accuracy is comparable across different demand scales. We also track **Forecast Bias (%)** (critical for supply chain because systematic under-forecasting causes stockouts while over-forecasting inflates holding cost) and **90% PICP** for uncertainty calibration.

### Q3: How are inventory purchasing recommendations made explainable?
Every recommendation follows a deterministic 6-step pipeline returning a structured audit JSON containing:
- Net inventory position (`on_hand + incoming - reserved`)
- Forecasted daily demand and model source
- Observed primary supplier lead-time mean and standard deviation
- Analytical Safety Stock ($z \sqrt{\bar{L}\sigma_d^2 + \bar{d}^2\sigma_L^2}$) and Reorder Point ($\bar{d}\bar{L} + SS$)
- Risk classification (`HIGH`/`MEDIUM`/`LOW`) and human-readable rationale string explaining why `REORDER`, `HOLD`, or `REDUCE_ORDER` was chosen.

### Q4: How does your MLOps monitoring detect production issues?
`src/ml/mlops/monitoring.py` evaluates four independent signals:
1. **Input Data Quality:** Duplicate keys, negative demand, missing calendar dates, and post-warmup missing feature rates (`FAIL` on integrity breaches).
2. **Distribution Drift:** Population Stability Index (PSI) comparing the trailing 60-day window against the prior 180-day reference window per series (`MODERATE >= 0.10`, `HIGH >= 0.25`).
3. **Model Degradation:** Compares the most recent walk-forward fold's WAPE against the mean of prior folds (`WARN` if WAPE worsens by `> 5` percentage points).
4. **Latency:** Measures artifact read/query timing plus per-request HTTP latency via `X-Process-Time-Ms`.