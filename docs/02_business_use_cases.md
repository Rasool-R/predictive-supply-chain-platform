# Business Use Cases & KPI Definitions

This document defines the operational questions the platform answers, the canonical mathematical formulas for every key performance indicator (KPI), and the decision-support contracts used across SQL, Python analytics, ML pipelines, backend APIs, and the frontend dashboard.

---

## 1. Analytical Boundary Contract

Every metric or output exposed by the platform belongs to exactly one of three layers:

| Layer | Label in API / UI | Nature of Output | Allowed Methods |
| :--- | :--- | :--- | :--- |
| **Descriptive** | `observed` | Verified historical business facts | SQL aggregations, deterministic Python math, descriptive statistics |
| **Predictive** | `predicted` | Forward-looking statistical estimates with error bounds | Time-series baselines, XGBoost, PatchTST/TFT, unsupervised anomaly scorers |
| **Decision Support** | `recommendation` | Actionable operational guidance derived from forecasts + rules | Transparent inventory formulas, risk thresholds, explainable rule engines |

---

## 2. Core Business Use Cases

### UC-01: Sales Performance & Revenue Diagnostics
- **Primary Users:** Executive, Business Analyst
- **Business Questions Answered:**
  1. What are total net revenue, order count, unit volume, and AOV over a selected date range?
  2. Which products and categories drive the largest share of revenue (Pareto contribution)?
  3. Which categories are growing or declining period-over-period (MoM, QoQ, YoY)?
  4. What recurring weekly or seasonal sales patterns exist?
  5. Which geographical regions generate the highest revenue and order density?
- **Layer:** Descriptive (`observed`)

### UC-02: Customer Behavior, Segmentation & Retention
- **Primary Users:** CRM Manager, Executive
- **Business Questions Answered:**
  1. Who are the highest-value customers based on Recency, Frequency, and Monetary (RFM) behavior?
  2. Which distinct behavioral customer segments emerge from clustering, and how profitable is each segment?
  3. How frequently do customers return, and which acquisition cohorts retain best over time?
  4. Which previously active customers are showing declining purchasing activity?
  5. *(Data-dependent)* Does repeat-purchase history support reliable Customer Lifetime Value (CLV) estimation, or should reporting remain restricted to historical cumulative spend?
- **Layer:** Descriptive (`observed`) for RFM/cohorts/historical spend; Predictive (`predicted`) only if validated forward-looking CLV is supported.

### UC-03: Multi-Horizon Demand Forecasting & Model Benchmarking
- **Primary Users:** Demand Planner, Data Analyst, Supply Chain Manager
- **Business Questions Answered:**
  1. What is the expected unit demand for a given product or category over the next $H$ periods (e.g., 7, 14, 28 days or 4–12 weeks)?
  2. How wide is the uncertainty interval around forecasted demand?
  3. How do Statistical Baselines, XGBoost, and PatchTST compare on walk-forward historical backtests across short and long horizons?
  4. Is a model systematically over-forecasting (positive bias) or under-forecasting (negative bias)?
- **Layer:** Predictive (`predicted`)

### UC-04: Inventory Risk Assessment & Purchase Planning
- **Primary Users:** Inventory & Supply Chain Manager
- **Business Questions Answered:**
  1. Which SKUs are currently at elevated risk of stockout within the upcoming supplier lead time?
  2. Which SKUs are overstocked with low turnover and excessive Days of Inventory Outstanding (DIO)?
  3. What are the recommended Safety Stock and Reorder Point (ROP) for each SKU?
  4. When should a purchase order be placed, for what quantity, and what exact assumptions drive that recommendation?
- **Workflow (Transparent 6-Step Decision Pipeline):**
  1. Retrieve multi-horizon demand forecast and forecast uncertainty.
  2. Estimate expected inventory consumption over the replenishment lead time.
  3. Incorporate current on-hand stock and confirmed incoming purchase orders.
  4. Apply supplier lead time and lead-time variability parameters.
  5. Compute stockout probability/risk indicator and overstock risk indicator.
  6. Output an explainable purchase recommendation with full calculation trace.
- **Layer:** Decision Support (`recommendation`)

### UC-05: Supplier Performance & Delivery Reliability
- **Primary Users:** Supply Chain Manager
- **Business Questions Answered:**
  1. What is each supplier's On-Time Delivery (OTD) rate?
  2. What are the average lead time and lead-time variability per supplier?
  3. Which suppliers exhibit recurring delivery delays that amplify stockout risk?
- **Layer:** Descriptive (`observed`), feeding into Decision Support (`recommendation`)

### UC-06: Operational Anomaly Monitoring
- **Primary Users:** Operations Analyst, Supply Chain Manager
- **Business Questions Answered:**
  1. Did a product, category, or region experience an unexpected demand spike or sharp drop?
  2. Are there abnormal order values, item quantities, or sudden inventory movements requiring investigation?
  3. What statistical deviation or anomaly score triggered the alert?
- **Governance Rule:** Every flagged anomaly is surfaced as an *investigation alert*, never automatically classified as confirmed fraud or system failure.
- **Layer:** Predictive / Unsupervised Detection (`predicted`)

---

## 3. Canonical KPI Dictionary & Mathematical Formulas

> **Convention:** Unless explicitly labeled as *Gross*, all revenue and demand metrics exclude cancelled, voided, and unavailable orders to maintain consistency between Sales Analytics and Demand Forecasting.

### A. Sales Metrics

| Metric | Formula / Definition | Notes |
| :--- | :--- | :--- |
| **Net Revenue** | $\text{Net Revenue} = \sum_{i \in \text{Valid Order Items}} (\text{unit\_price}_i \times \text{quantity}_i)$ | Excludes cancelled orders; freight/shipping tracked separately from product revenue. |
| **Gross Order Value (GMV)** | $\text{GMV} = \sum_{o \in \text{Valid Orders}} (\text{item\_subtotal}_o + \text{shipping}_o)$ | Represents total customer checkout value. |
| **Average Order Value (AOV)** | $\text{AOV} = \frac{\text{Net Revenue}}{\text{Count of Distinct Valid Orders}}$ | Computed at the order level, not the line-item level. |
| **Period-over-Period Growth** | $\text{Growth}_{t} = \frac{V_t - V_{t-1}}{V_{t-1}} \times 100\%$ | Undefined/null if $V_{t-1} = 0$; never coerced to arbitrary constants. |
| **Revenue Contribution Share** | $\text{Share}_p = \frac{\text{Net Revenue}_p}{\text{Total Net Revenue}} \times 100\%$ | Used for Pareto (80/20) product and category ranking. |

### B. Customer Metrics

| Metric | Formula / Definition | Notes |
| :--- | :--- | :--- |
| **Recency ($R$)** | $R_c = t_{\text{ref}} - \max(t_{\text{order}, c})$ | Days elapsed between customer $c$'s most recent valid order and reference snapshot date $t_{\text{ref}}$. |
| **Frequency ($F$)** | $F_c = \text{Count of Distinct Valid Orders by customer } c$ | Measured within the analysis window. |
| **Monetary ($M$)** | $M_c = \sum_{o \in \text{Orders}_c} \text{Net Revenue}_o$ | Historical observed spend (not predictive CLV). |
| **Repeat Purchase Rate** | $\text{RPR} = \frac{\text{Customers with } F_c \ge 2}{\text{Total Active Customers}} \times 100\%$ | Primary indicator of whether forward-looking CLV modeling is viable. |
| **Cohort Retention Rate** | $\text{Retention}_{k, m} = \frac{\text{Active Customers from Cohort } k \text{ in Period } m}{\text{Initial Size of Cohort } k} \times 100\%$ | Cohort $k$ is defined by the customer's first valid purchase month. |

### C. Demand Forecasting Evaluation Metrics

Let $y_t$ be actual demand and $\hat{y}_t$ be predicted demand across evaluation points $t = 1, \dots, n$.

| Metric | Formula | Purpose |
| :--- | :--- | :--- |
| **MAE** | $\text{MAE} = \frac{1}{n}\sum_{t=1}^{n} \lvert y_t - \hat{y}_t \rvert$ | Average absolute unit error; directly interpretable in units sold. |
| **RMSE** | $\text{RMSE} = \sqrt{\frac{1}{n}\sum_{t=1}^{n} (y_t - \hat{y}_t)^2}$ | Penalizes large forecast misses more heavily than MAE. |
| **WAPE** | $\text{WAPE} = \frac{\sum_{t=1}^{n} \lvert y_t - \hat{y}_t \rvert}{\sum_{t=1}^{n} \lvert y_t \rvert} \times 100\%$ | Scale-free percentage error robust to zero-demand days (preferred over MAPE in retail). |
| **MASE** | $\text{MASE} = \frac{\text{MAE}}{\frac{1}{T-s}\sum_{t=s+1}^{T} \lvert y_t^{\text{train}} - y_{t-s}^{\text{train}} \rvert}$ | Compares model error directly against a seasonal naive benchmark of period $s$ ($\text{MASE} < 1$ beats naive). |
| **Forecast Bias** | $\text{Bias} = \frac{\sum_{t=1}^{n} (\hat{y}_t - y_t)}{\sum_{t=1}^{n} y_t} \times 100\%$ | Positive bias signals systematic over-forecasting (overstock risk); negative bias signals under-forecasting (stockout risk). |
| **Interval Coverage (PICP)** | $\text{PICP} = \frac{1}{n}\sum_{t=1}^{n} \mathbb{I}(y_t \in [\hat{L}_t, \hat{U}_t])$ | Evaluates calibration of probabilistic prediction intervals (e.g., 80% or 90% nominal coverage). |

### D. Inventory & Supply Chain Metrics

Let $\bar{d}$ be expected daily demand (from forecast or historical baseline), $\sigma_d$ be daily demand standard deviation (or forecast residual standard deviation), $\bar{L}$ be average supplier lead time in days, $\sigma_L$ be lead-time standard deviation in days, and $z$ be the standard normal quantile for target service level $\alpha$ (e.g., $z \approx 1.645$ for 95% cycle service level).

| Metric | Formula | Operational Meaning |
| :--- | :--- | :--- |
| **Inventory Turnover** | $\text{Turnover} = \frac{\text{Units Sold (or COGS) in Period}}{\text{Average Inventory in Period}}$ | Measures how fast stock sells through; low values indicate slow-moving or overstocked SKUs. |
| **Days of Inventory Outstanding (DIO)** | $\text{DIO} = \frac{\text{Average Inventory}}{\bar{d}}$ | Expected number of days current stock will last at expected demand rate. |
| **Safety Stock ($SS$)** | **Full (variable demand & lead time):** $SS = z \cdot \sqrt{\bar{L}\sigma_d^2 + \bar{d}^2\sigma_L^2}$ <br> **Constant lead time ($\sigma_L = 0$):** $SS = z \cdot \sigma_d \cdot \sqrt{\bar{L}}$ | Buffer inventory protecting against demand spikes and supplier delays. |
| **Reorder Point ($ROP$)** | $ROP = (\bar{d} \times \bar{L}) + SS$ | Inventory position threshold at which a replenishment order should be triggered. |
| **Inventory Position ($IP$)** | $IP = \text{On-Hand Stock} + \text{Incoming Orders} - \text{Committed/Backordered Units}$ | True available inventory accounting for in-transit replenishment. |
| **Stockout Rate** | $\text{Stockout Rate} = \frac{\text{Days (or Orders) with Zero Available Stock}}{\text{Total Observed Days (or Orders)}} \times 100\%$ | Measures frequency of unmet demand. |
| **On-Time Delivery (OTD) Rate** | $\text{OTD} = \frac{\text{Deliveries with } t_{\text{actual}} \le t_{\text{promised}}}{\text{Total Completed Deliveries}} \times 100\%$ | Primary indicator of supplier/carrier reliability. |
| **Lead Time Variability** | $\sigma_L = \text{StdDev}(t_{\text{actual}} - t_{\text{ordered}})$ | Quantifies unpredictability of replenishment schedules. |

---

## 4. Recommendation Explainability Contract

Every inventory recommendation generated by the system must include a structured audit payload containing:
- `product_id` and `evaluation_date`
- `data_provenance`: explicit indicator of whether stock/supplier parameters are `real` or `synthetic_simulation`
- `inventory_position` (`on_hand`, `incoming_orders`)
- `forecast_summary` (`model_name`, `expected_daily_demand`, `demand_std`, `horizon_days`)
- `lead_time_summary` (`avg_lead_time_days`, `lead_time_std_days`, `target_service_level`)
- `computed_thresholds` (`safety_stock`, `reorder_point`, `days_of_supply`)
- `risk_classification` (`stockout_risk`, `overstock_risk`)
- `recommended_action` (e.g., `REORDER`, `HOLD`, `REDUCE_ORDER`) with a human-readable explanation referencing the exact numeric triggers.