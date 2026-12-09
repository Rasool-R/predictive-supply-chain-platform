# Data Requirements, Canonical Entities & Governance

---

## 1. Objective

This document specifies the canonical business entities required to support sales analytics, customer behavior modeling, multi-horizon demand forecasting, inventory optimization, and supplier performance evaluation. It also establishes strict data quality rules and transparent governance for handling missing real-world entities.

---

## 2. Canonical Business Entities

The exact physical PostgreSQL schema adapts to verified public dataset availability while adhering to the following logical domain model:

### Core Transactional Entities (Mandatory — Real Data Required)
| Entity | Primary Key | Key Attributes | Analytical Consumers |
| :--- | :--- | :--- | :--- |
| **`customers`** | `customer_id` | `customer_unique_id`, `city`, `state`, `region`, `postal_code` | Sales (regional), Customer RFM, Cohorts, Segmentation |
| **`products`** | `product_id` | `category_id`, `sku`, `unit_cost` (if available), `weight`, `dimensions` | Sales, Demand Forecasting, Inventory |
| **`product_categories`** | `category_id` | `category_name`, `parent_category` (optional) | Sales, Category-Level Forecasting |
| **`orders`** | `order_id` | `customer_id` (FK), `order_status`, `order_timestamp`, `approved_timestamp`, `delivered_timestamp`, `estimated_delivery_timestamp` | Sales, Cohorts, Forecasting, Delivery Delay Analysis |
| **`order_items`** | `(order_id, item_seq)` | `order_id` (FK), `product_id` (FK), `supplier_id`/`seller_id` (FK), `quantity`, `unit_price`, `freight_value` | Net Revenue, Unit Demand, Product Ranking |
| **`payments`** | `(order_id, payment_seq)` | `order_id` (FK), `payment_type`, `installments`, `payment_value` | Checkout / GMV Reconciliation |

### Supply Chain & Fulfillment Entities (Real Where Available; Explicitly Governed If Absent)
| Entity | Primary Key | Key Attributes | Analytical Consumers |
| :--- | :--- | :--- | :--- |
| **`suppliers`** (or `sellers`) | `supplier_id` | `supplier_name`, `city`, `state`, `region` | Supplier Performance, Lead-Time Analysis |
| **`shipping_records` / `supplier_deliveries`** | `delivery_id` | `order_id` (FK), `supplier_id` (FK), `shipped_at`, `promised_at`, `delivered_at`, `delay_days` | On-Time Delivery (OTD), Lead-Time Variability |
| **`inventory_snapshots`** | `(snapshot_date, product_id)` | `product_id` (FK), `on_hand_qty`, `reserved_qty`, `data_source_type` | Stockout/Overstock Risk, DIO, Turnover |
| **`inventory_movements`** | `movement_id` | `product_id` (FK), `movement_timestamp`, `movement_type`, `quantity_delta`, `data_source_type` | Inventory Reconciliation, Anomaly Detection |
| **`purchase_orders`** | `po_id` | `supplier_id` (FK), `product_id` (FK), `ordered_at`, `expected_arrival_at`, `received_at`, `ordered_qty`, `status`, `data_source_type` | Incoming Stock, Reorder Planning, Lead Time |

### External & Reference Entities
| Entity | Primary Key | Key Attributes | Analytical Consumers |
| :--- | :--- | :--- | :--- |
| **`calendar_dates`** | `date` | `day_of_week`, `week_of_year`, `month`, `quarter`, `year`, `is_weekend`, `is_holiday`, `holiday_name` | Seasonality, Known-Future Forecasting Covariates |

---

## 3. Logical Relationships

```text
product_categories (1) ----< (N) products
customers          (1) ----< (N) orders
orders             (1) ----< (N) order_items >---- (1) products
orders             (1) ----< (N) payments
suppliers          (1) ----< (N) order_items
suppliers          (1) ----< (N) purchase_orders >---- (1) products
products           (1) ----< (N) inventory_snapshots
products           (1) ----< (N) inventory_movements
calendar_dates     (1) ----< (N) orders (via order_date)
```

## 4. Dataset Selection Criteria

Candidate public e-commerce and retail datasets must be evaluated against six criteria prior to database schema implementation:

1. **Temporal Depth & Continuity:** Minimum 18–24 months of continuous transactional history to capture annual seasonality and enable walk-forward validation.
2. **Relational Richness:** Presence of explicit identifiers linking orders, order line items, products, categories, and customers.
3. **Customer Identity Persistence:** Ability to track repeat purchases for the same underlying customer across multiple orders (critical for retention cohorts and evaluating CLV feasibility).
4. **Supply Chain & Fulfillment Signals:** Availability of seller/supplier identifiers and promised vs. actual delivery timestamps to compute authentic lead times and delivery delays.
5. **Demand Signal Density:** Sufficient non-zero daily/weekly sales volume at product and category levels to train and fairly benchmark statistical, tree-based, and attention-based forecasting models.
6. **Licensing & Reproducibility:** Publicly accessible with clear usage terms so pipelines can be reproduced without proprietary data locks.

---

## 5. Data Quality & Validation Requirements

All ingestion pipelines must enforce and report the following checks before promoting data to analytical tables:

- **Schema & Type Validation:** Strict enforcement of timestamps (UTC-normalized or consistently timezone-aware), numeric precision (`NUMERIC` for currency, `INTEGER` for quantities), and string identifiers.
- **Primary & Foreign Key Integrity:** Zero orphaned line items, payments, or customer/product references.
- **Duplicate Handling:** Explicit deduplication rules with logged counts of removed or flagged records.
- **Missing Value Profiling:** Automated per-column null-rate reporting; domain-justified imputation or filtering (no silent row drops without logging).
- **Domain & Sanity Constraints:**
  - `unit_price >= 0` and `quantity > 0` for valid completed sales.
  - Chronological consistency checks (e.g., `delivered_timestamp >= order_timestamp`; anomalies logged and quarantined rather than silently overwritten).
  - Explicit handling of cancelled/returned orders via `order_status` flags.
- **Outlier Investigation:** Statistical outliers in price, order size, or delivery delay are inspected and preserved with flags rather than blindly clipped, preserving real anomaly detection signals.

---

## 6. Missing Entity Governance & Synthetic Data Policy

Public e-commerce datasets rarely include complete internal warehouse ledgers (such as daily `inventory_snapshots` or internal `purchase_orders`) alongside customer transactions. To preserve analytical integrity:

1. **No Silent Fabrication:** Missing real-world attributes or entities must not be invented as real observations or mixed invisibly into historical tables.
2. **Explicit Documentation:** Every gap in the selected dataset must be documented in the Data Quality & Selection Report.
3. **Isolated Synthetic Simulation Layer (Only If Needed for Demonstration):**
   - If inventory snapshot or purchase order records do not exist in the selected dataset, any simulated inventory state generated from real historical demand must carry an explicit `data_source_type = 'synthetic_simulation'` marker and reside in clearly separated tables or schemas.
   - All API responses and UI widgets consuming simulated inventory parameters must expose a visible provenance badge distinguishing observed real-world data from simulated operational parameters.
4. **CLV & Retention Guardrail:** If the selected dataset exhibits very low repeat-purchase density (common in single-transaction marketplace exports), the platform will explicitly report observed repeat behavior and refrain from publishing unreliable predictive CLV scores.

---

## 7. Key Assumptions & Known Limitations

- **Demand vs. Censored Sales:** Transactional sales records reflect *fulfilled demand*, not unobserved lost sales during historical stockouts. Forecasts estimate observed demand unless verified stockout flags exist.
- **Granularity Trade-offs:** Sparse low-velocity SKUs may exhibit intermittent zero-inflated daily demand; forecasting models must evaluate appropriate aggregation levels (top SKUs and product categories at daily/weekly frequency) rather than forcing noisy daily predictions on SKUs with minimal transaction history.
- **Currency & Pricing Stability:** Unless historical price-change logs or promotional calendars are explicitly present in the source dataset, price elasticity and promotional lift cannot be assumed as known-future covariates.
- **Hardware & Scale Scope:** Data pipelines and model experiments are designed to run reliably on local workstation hardware (CPU or single consumer GPU) before any cloud scaling considerations.