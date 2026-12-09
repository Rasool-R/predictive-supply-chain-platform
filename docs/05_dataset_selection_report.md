# Dataset Research & Selection Report

---

## 1. Objective

Evaluate publicly available e-commerce and retail datasets against the canonical data requirements (`docs/04_data_requirements.md`) to select a transparent, reproducible data foundation supporting sales analytics, customer behavior modeling, demand forecasting, supplier delivery evaluation, and inventory intelligence.

---

## 2. Candidate Datasets Evaluated

| Criterion | Olist Brazilian E-Commerce (Kaggle) | UCI Online Retail II | DataCo Smart Supply Chain | Store Sales — Time Series Forecasting (Favorita) |
| :--- | :--- | :--- | :--- | :--- |
| **Temporal Span** | ~2 years (Sep 2016 – Oct 2018) | ~2 years (Dec 2009 – Dec 2011) | ~3 years (2015 – 2018) | ~4.5 years (2013 – 2017) |
| **Relational Structure** | 9 normalized CSV tables (orders, items, products, categories, customers, sellers, payments, reviews, geolocation) | Single flat invoice table | Single flat denormalized table | Multi-table (transactions, stores, holidays, oil, sales) |
| **Sales & Category Depth** | Strong (~100k orders, 70+ translated categories, item price & freight separated) | Strong transaction volume; lacks formal category hierarchy | Moderate; mixed B2B/B2C synthetic-like patterns | Very strong daily SKU/family volume |
| **Customer Identity & RFM** | Full customer records with `customer_unique_id` and geography | Strong repeat-purchase depth; UK-heavy with missing Customer IDs | Customer IDs present; noisy segment attributes | **None** (no customer-level identifier) |
| **Supply Chain & Fulfillment** | **Strong:** explicit `seller_id`, carrier handoff, promised vs. actual delivery timestamps | **None** (no seller, shipping, or delivery timestamps) | Shipping & delivery status columns present; mixed data quality | **None** (no supplier or delivery lead-time data) |
| **Warehouse Inventory Snapshots** | **Absent** | **Absent** | **Absent** (no daily stock ledger) | **Absent** |
| **Data Quality & Authenticity** | Real anonymized marketplace records with realistic operational edge cases | Real wholesale/retail invoices with returns/cancellations | Known anomalies and synthetic artifacts | Real supermarket POS data |
| **License / Accessibility** | CC BY-NC-SA 4.0 (Public on Kaggle) | CC BY 4.0 (UCI ML Repository) | Public on Kaggle / Mendeley | Public Kaggle Competition Dataset |

---

## 3. Selected Primary Dataset

**Selected Dataset:** **Olist Brazilian E-Commerce Public Dataset** (`olistbr/brazilian-ecommerce`).

### Technical Justification
1. **Best End-to-End Relational Coverage:** Unlike flat retail datasets or POS-only forecasting benchmarks (such as Favorita), Olist natively links customers, orders, line items, products, translated categories, payments, geographic regions, and sellers across normalized relational tables—ideal for a PostgreSQL schema with strict foreign keys.
2. **Authentic Fulfillment & Supplier Signals:** Olist provides real `order_purchase_timestamp`, `order_approved_at`, `order_delivered_carrier_date`, `order_delivered_customer_date`, and `order_estimated_delivery_date` linked to `seller_id`. This enables genuine On-Time Delivery (OTD) rate, delivery delay, and supplier lead-time variability analysis without fabricating fulfillment logs.
3. **Separated Revenue Components:** Item `price` and `freight_value` are tracked independently per order line item, directly supporting canonical Net Revenue vs. GMV separation.
4. **Local Workstation Feasibility:** At ~100k orders (~120 MB uncompressed), the dataset supports fast local PostgreSQL ingestion, full walk-forward validation, and controlled PatchTST experiments on consumer CPU/GPU hardware.

---

## 4. Documented Gaps, Limitations & Governance Strategy

To maintain strict analytical honesty, the following gaps in Olist are explicitly documented and governed:

| Missing / Limited Capability | Observed Gap in Olist | Platform Governance & Handling Strategy |
| :--- | :--- | :--- |
| **Inventory Snapshots & Movements** | No real warehouse stock levels (`on_hand_qty`) or daily stock movements exist in Olist. | Inventory monitoring and reorder recommendations will consume real historical demand, real demand forecasts, and real seller lead times combined with an **explicitly isolated synthetic simulation layer** (`data_source_type = 'synthetic_simulation'`) stored in dedicated tables and surfaced with a provenance flag in all API/UI responses. |
| **Purchase Orders (POs)** | No internal replenishment PO ledger exists. | Incoming replenishment schedules are modeled transparently inside the isolated synthetic inventory layer with documented assumptions. |
| **Repeat Purchase Density & CLV** | Marketplace customer repeat rates in Olist are typically low (single-digit percentage of unique customers place 2+ orders). | Observed RFM, clustering segmentation, repeat purchase rates, and acquisition cohorts will be computed honestly from `customer_unique_id`. Predictive forward-looking CLV will **not** be claimed as reliable if profiling confirms insufficient repeat-purchase depth. |
| **Unit Cost & Margin** | Product unit cost (COGS) is not provided; only selling `price` and `freight_value` exist. | Sales analytics reports Net Revenue and GMV. Inventory Turnover is computed in **unit terms** ($\text{Units Sold} / \text{Average Inventory Units}$) rather than fabricated COGS. |
| **SKU-Level Demand Sparsity** | Many individual products have sparse daily sales; certain periods (e.g., early late-2016 and final incomplete month in late-2018) have boundary truncation. | Profiling will identify valid active date boundaries. Multi-horizon demand forecasting will target well-populated aggregation levels (top product categories and high-velocity SKUs at daily/weekly granularity). |
| **Holiday & Calendar Covariates** | No built-in calendar table. | A deterministic `calendar_dates` dimension table will be generated covering Brazilian national holidays and standard calendar attributes (day of week, weekend, month, Black Friday) as known-future covariates. |

---

## 5. Canonical Integration Strategy

1. **Raw Zone (`data/raw/olist/`):** Immutable source CSV files excluded from Git version control.
2. **Automated Profiling:** Every source CSV is programmatically profiled for row counts, null rates, duplicates, timestamp bounds, and referential integrity prior to schema creation (`docs/08_data_quality_report.md`).
3. **Canonical PostgreSQL Layer:**
   - Real marketplace entities map directly to normalized tables (`customers`, `product_categories`, `products`, `sellers`, `orders`, `order_items`, `payments`, `calendar_dates`).
   - Category names are enriched via `product_category_name_translation.csv` with explicit fallback handling for untranslated or null categories (`unknown`).
   - Synthetic inventory simulation tables (when introduced) remain strictly separated from observed transactional tables with explicit `data_source_type` provenance columns.