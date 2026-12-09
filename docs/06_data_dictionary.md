# Canonical Data Dictionary

Defines the normalized PostgreSQL tables, column specifications, constraints, source mappings, and cleaning rules derived from the verified Olist Brazilian E-Commerce data quality audit (`docs/08_data_quality_report.md`).

---

## 1. Schema Governance & Global Conventions

- **Timestamps:** Stored as `TIMESTAMP WITHOUT TIME ZONE` normalized to consistent marketplace time (source timestamps contain zero parse errors).
- **Monetary Values:** Stored as `NUMERIC(12, 2)` in Brazilian Real (BRL) to prevent floating-point rounding errors.
- **Valid Sales Filter:** Unless explicitly analyzing cancellations, sales and demand pipelines filter to valid orders (`order_status NOT IN ('canceled', 'unavailable')` or `order_status = 'delivered'` for fulfillment metrics).
- **Active Continuous Modeling Window:** Raw tables preserve all valid orders (`2016-09-04` to `2018-10-17`). Time-series forecasting and period-over-period comparisons apply the verified continuous boundary **`2017-01-01` to `2018-08-31`** to exclude truncated boundary months (`2016-09` through `2016-12` and `2018-09` through `2018-10`).
- **Customer Repeat-Purchase Guardrail:** Verified repeat purchase rate is **3.12%** (2,997 of 96,096 unique customers). Customer analytics computes observed RFM, clustering, and acquisition cohorts, and explicitly avoids claiming reliable predictive forward-looking CLV.
- **Synthetic Data Isolation:** Because Olist contains no warehouse stock ledger, operational inventory simulation tables reside in dedicated `synthetic_*` tables carrying an explicit `data_source_type = 'synthetic_simulation'` provenance marker.

---

## 2. Core Observed Tables (Real Marketplace Data)

### 2.1 `product_categories`
Source: `product_category_name_translation.csv` (71 rows) + explicit mapping for 2 untranslated categories and 1 `unknown` fallback (74 canonical rows).

| Column | PostgreSQL Type | Constraints | Description & Cleaning Rule |
| :--- | :--- | :--- | :--- |
| `category_name_pt` | `VARCHAR(100)` | `PRIMARY KEY` | Original Portuguese category key. Null product categories map to `'unknown'`. |
| `category_name_en` | `VARCHAR(100)` | `NOT NULL` | Standardized English name. Untranslated mappings: `pc_gamer` -> `pc_gamer`, `portateis_cozinha_e_preparadores_de_alimentos` -> `portable_kitchen_food_preparers`, `unknown` -> `unknown`. |

---

### 2.2 `geolocation_zip_prefixes`
Source: `olist_geolocation_dataset.csv` (1,000,163 raw rows with 261,831 exact duplicates), deduplicated and aggregated to one canonical coordinate per 5-digit ZIP prefix.

| Column | PostgreSQL Type | Constraints | Description & Cleaning Rule |
| :--- | :--- | :--- | :--- |
| `zip_code_prefix` | `VARCHAR(10)` | `PRIMARY KEY` | Zero-padded 5-digit Brazilian ZIP prefix. |
| `latitude` | `DOUBLE PRECISION` | `NOT NULL` | Median latitude per `zip_code_prefix` (robust to GPS outliers). |
| `longitude` | `DOUBLE PRECISION` | `NOT NULL` | Median longitude per `zip_code_prefix`. |
| `city` | `VARCHAR(100)` | `NOT NULL` | Normalized lowercase mode city name. |
| `state` | `CHAR(2)` | `NOT NULL` | Uppercase 2-letter Brazilian state code (UF). |

---

### 2.3 `customers`
Source: `olist_customers_dataset.csv` (99,441 rows; zero PK duplicates, zero nulls).

| Column | PostgreSQL Type | Constraints | Description & Cleaning Rule |
| :--- | :--- | :--- | :--- |
| `customer_id` | `VARCHAR(64)` | `PRIMARY KEY` | Order-scoped customer key referenced by `orders`. |
| `customer_unique_id` | `VARCHAR(64)` | `NOT NULL`, `INDEX` | Persistent cross-order customer identity (96,096 distinct entities) used for RFM, retention, and cohorts. |
| `zip_code_prefix` | `VARCHAR(10)` | `NOT NULL`, `INDEX` | Zero-padded 5-digit customer ZIP prefix. |
| `city` | `VARCHAR(100)` | `NOT NULL` | Normalized lowercase customer city. |
| `state` | `CHAR(2)` | `NOT NULL`, `INDEX` | Uppercase 2-letter Brazilian state code (regional analytics). |

---

### 2.4 `sellers`
Source: `olist_sellers_dataset.csv` (3,095 rows; zero PK duplicates, zero nulls). Serves as the supplier entity for fulfillment and lead-time analytics.

| Column | PostgreSQL Type | Constraints | Description & Cleaning Rule |
| :--- | :--- | :--- | :--- |
| `seller_id` | `VARCHAR(64)` | `PRIMARY KEY` | Unique seller / supplier identifier. |
| `zip_code_prefix` | `VARCHAR(10)` | `NOT NULL` | Zero-padded 5-digit seller ZIP prefix. |
| `city` | `VARCHAR(100)` | `NOT NULL` | Normalized lowercase seller city. |
| `state` | `CHAR(2)` | `NOT NULL`, `INDEX` | Uppercase 2-letter Brazilian state code. |

---

### 2.5 `products`
Source: `olist_products_dataset.csv` (32,951 rows; zero PK duplicates). Source column spelling typos (`product_name_lenght`, `product_description_lenght`) are corrected during ingestion.

| Column | PostgreSQL Type | Constraints | Description & Cleaning Rule |
| :--- | :--- | :--- | :--- |
| `product_id` | `VARCHAR(64)` | `PRIMARY KEY` | Unique product (SKU) identifier. |
| `category_name_pt` | `VARCHAR(100)` | `NOT NULL`, `FK -> product_categories` | Nulls (610 rows) imputed explicitly to `'unknown'`. |
| `product_name_length` | `INTEGER` | `NULLABLE`, `CHECK >= 0` | Character count of product title (610 nulls preserved). |
| `product_description_length` | `INTEGER` | `NULLABLE`, `CHECK >= 0` | Character count of product description (610 nulls preserved). |
| `product_photos_qty` | `INTEGER` | `NULLABLE`, `CHECK >= 0` | Number of listing photos (610 nulls preserved). |
| `product_weight_g` | `NUMERIC(10, 2)` | `NULLABLE`, `CHECK >= 0` | Product weight in grams (2 nulls preserved). |
| `product_length_cm` | `NUMERIC(8, 2)` | `NULLABLE`, `CHECK >= 0` | Package length in cm (2 nulls preserved). |
| `product_height_cm` | `NUMERIC(8, 2)` | `NULLABLE`, `CHECK >= 0` | Package height in cm (2 nulls preserved). |
| `product_width_cm` | `NUMERIC(8, 2)` | `NULLABLE`, `CHECK >= 0` | Package width in cm (2 nulls preserved). |

---

### 2.6 `orders`
Source: `olist_orders_dataset.csv` (99,441 rows; zero PK duplicates, zero orphaned customers).

| Column | PostgreSQL Type | Constraints | Description & Cleaning Rule |
| :--- | :--- | :--- | :--- |
| `order_id` | `VARCHAR(64)` | `PRIMARY KEY` | Unique order identifier. |
| `customer_id` | `VARCHAR(64)` | `NOT NULL`, `FK -> customers`, `INDEX` | Order-scoped customer reference. |
| `order_status` | `VARCHAR(32)` | `NOT NULL`, `INDEX` | Allowed values: `delivered`, `shipped`, `canceled`, `unavailable`, `invoiced`, `processing`, `created`, `approved`. |
| `order_purchase_timestamp` | `TIMESTAMP` | `NOT NULL`, `INDEX` | Customer checkout timestamp. |
| `order_approved_at` | `TIMESTAMP` | `NULLABLE` | Payment approval timestamp (160 nulls preserved). |
| `order_delivered_carrier_date` | `TIMESTAMP` | `NULLABLE` | Seller handoff to carrier (1,783 nulls preserved). |
| `order_delivered_customer_date` | `TIMESTAMP` | `NULLABLE` | Actual customer delivery timestamp (2,965 nulls preserved). |
| `order_estimated_delivery_date` | `TIMESTAMP` | `NOT NULL` | Promised delivery deadline shown at checkout. |
| `delivery_lead_time_days` | `NUMERIC(8, 2)` | `NULLABLE` | Derived: `(delivered_customer_date - purchase_timestamp)` in days for delivered orders. |
| `delivery_delay_days` | `NUMERIC(8, 2)` | `NULLABLE` | Derived: `(delivered_customer_date - estimated_delivery_date)` in days (`<= 0` means on-time). |
| `has_chronology_anomaly` | `BOOLEAN` | `NOT NULL`, `DEFAULT FALSE` | Flags verified timestamp inversions (166 `carrier < purchase`, 23 `delivered < carrier`) without altering raw timestamps. |

---

### 2.7 `order_items`
Source: `olist_order_items_dataset.csv` (112,650 rows; zero PK duplicates, zero orphans, zero non-positive prices or negative freight). Note: 775 orders in `orders` have zero line items (predominantly `unavailable`, `canceled`, or `created`).

| Column | PostgreSQL Type | Constraints | Description & Cleaning Rule |
| :--- | :--- | :--- | :--- |
| `order_id` | `VARCHAR(64)` | `PK (1/2)`, `FK -> orders` | Parent order identifier. |
| `order_item_id` | `INTEGER` | `PK (2/2)`, `CHECK >= 1` | Sequential item index within the order (each row represents 1 unit sold). |
| `product_id` | `VARCHAR(64)` | `NOT NULL`, `FK -> products`, `INDEX` | Purchased SKU identifier. |
| `seller_id` | `VARCHAR(64)` | `NOT NULL`, `FK -> sellers`, `INDEX` | Fulfilling seller / supplier identifier. |
| `shipping_limit_date` | `TIMESTAMP` | `NOT NULL` | Seller deadline to hand item over to carrier. |
| `price` | `NUMERIC(12, 2)` | `NOT NULL`, `CHECK > 0` | Item selling price excluding freight (used for Net Revenue). |
| `freight_value` | `NUMERIC(12, 2)` | `NOT NULL`, `CHECK >= 0` | Item shipping charge (added to `price` for GMV). |

---

### 2.8 `order_payments`
Source: `olist_order_payments_dataset.csv` (103,886 rows; zero PK duplicates, zero orphans). Note: 1 order has zero payments; 9 rows have `payment_value = 0` (retained and allowed via `CHECK >= 0`).

| Column | PostgreSQL Type | Constraints | Description & Cleaning Rule |
| :--- | :--- | :--- | :--- |
| `order_id` | `VARCHAR(64)` | `PK (1/2)`, `FK -> orders` | Parent order identifier. |
| `payment_sequential` | `INTEGER` | `PK (2/2)`, `CHECK >= 1` | Sequence number when an order uses multiple payment instruments. |
| `payment_type` | `VARCHAR(32)` | `NOT NULL`, `INDEX` | Payment method (`credit_card`, `boleto`, `voucher`, `debit_card`, `not_defined`). |
| `payment_installments` | `INTEGER` | `NOT NULL`, `CHECK >= 0` | Number of payment installments selected. |
| `payment_value` | `NUMERIC(12, 2)` | `NOT NULL`, `CHECK >= 0` | Transaction amount for this payment sequence. |

---

### 2.9 `order_reviews`
Source: `olist_order_reviews_dataset.csv` (99,224 rows). Because raw `review_id` contains 814 duplicates across multi-order reviews, the canonical primary key is composite `(review_id, order_id)`.

| Column | PostgreSQL Type | Constraints | Description & Cleaning Rule |
| :--- | :--- | :--- | :--- |
| `review_id` | `VARCHAR(64)` | `PK (1/2)` | Review identifier. |
| `order_id` | `VARCHAR(64)` | `PK (2/2)`, `FK -> orders`, `INDEX` | Reviewed order identifier. |
| `review_score` | `SMALLINT` | `NOT NULL`, `CHECK BETWEEN 1 AND 5` | Customer satisfaction rating (1 to 5). |
| `review_comment_title` | `TEXT` | `NULLABLE` | Optional short review title (88.34% null). |
| `review_comment_message` | `TEXT` | `NULLABLE` | Optional free-text comment (58.70% null). |
| `review_creation_date` | `TIMESTAMP` | `NOT NULL` | Timestamp survey was sent. |
| `review_answer_timestamp` | `TIMESTAMP` | `NULLABLE` | Timestamp customer submitted response. |

---

## 3. Reference Dimension Table

### 3.1 `calendar_dates`
Source: Deterministically generated calendar dimension covering `2016-09-01` through `2020-12-31` for known-future forecasting covariates and time-based aggregations.

| Column | PostgreSQL Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `calendar_date` | `DATE` | `PRIMARY KEY` | Calendar date (`YYYY-MM-DD`). |
| `year` | `SMALLINT` | `NOT NULL` | Calendar year. |
| `quarter` | `SMALLINT` | `NOT NULL` | Calendar quarter (1–4). |
| `month` | `SMALLINT` | `NOT NULL` | Calendar month (1–12). |
| `week_of_year` | `SMALLINT` | `NOT NULL` | ISO week number (1–53). |
| `day_of_month` | `SMALLINT` | `NOT NULL` | Day of month (1–31). |
| `day_of_week` | `SMALLINT` | `NOT NULL` | ISO day of week (1=Monday .. 7=Sunday). |
| `is_weekend` | `BOOLEAN` | `NOT NULL` | `TRUE` for Saturday and Sunday. |
| `is_holiday` | `BOOLEAN` | `NOT NULL` | `TRUE` for Brazilian national holidays and major retail events (e.g., Black Friday). |
| `holiday_name` | `VARCHAR(100)` | `NULLABLE` | Official holiday or retail event label when `is_holiday = TRUE`. |

---

## 4. Isolated Synthetic Operational Tables (Inventory Simulation Layer)

These tables are strictly separated from observed Olist records and are populated only by transparent, seeded simulation derived from real historical product demand and real seller lead times.

### 4.1 `synthetic_inventory_snapshots`

| Column | PostgreSQL Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `snapshot_date` | `DATE` | `PK (1/2)` | Daily inventory snapshot date. |
| `product_id` | `VARCHAR(64)` | `PK (2/2)`, `FK -> products` | Product SKU identifier. |
| `on_hand_qty` | `INTEGER` | `NOT NULL`, `CHECK >= 0` | Simulated units physically available in stock. |
| `incoming_qty` | `INTEGER` | `NOT NULL`, `CHECK >= 0` | Simulated units currently in transit from open purchase orders. |
| `reserved_qty` | `INTEGER` | `NOT NULL`, `CHECK >= 0` | Simulated units committed to unfulfilled orders. |
| `data_source_type` | `VARCHAR(32)` | `NOT NULL`, `CHECK = 'synthetic_simulation'` | Mandatory provenance label preventing confusion with real observations. |

### 4.2 `synthetic_purchase_orders`

| Column | PostgreSQL Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `po_id` | `VARCHAR(64)` | `PRIMARY KEY` | Synthetic purchase order identifier. |
| `product_id` | `VARCHAR(64)` | `NOT NULL`, `FK -> products`, `INDEX` | Replenished product identifier. |
| `seller_id` | `VARCHAR(64)` | `NOT NULL`, `FK -> sellers`, `INDEX` | Supplying seller identifier. |
| `ordered_at` | `DATE` | `NOT NULL` | Replenishment order creation date. |
| `expected_arrival_at` | `DATE` | `NOT NULL` | Expected delivery date derived from seller historical lead time. |
| `received_at` | `DATE` | `NULLABLE` | Actual arrival date (`NULL` while in transit). |
| `ordered_qty` | `INTEGER` | `NOT NULL`, `CHECK > 0` | Ordered replenishment unit quantity. |
| `status` | `VARCHAR(32)` | `NOT NULL` | `open`, `in_transit`, `received`, or `delayed`. |
| `data_source_type` | `VARCHAR(32)` | `NOT NULL`, `CHECK = 'synthetic_simulation'` | Mandatory provenance label. |