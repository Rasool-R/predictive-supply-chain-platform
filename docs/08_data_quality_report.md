# Raw Data Quality Report

Automated profiling audit of the Olist Brazilian E-Commerce raw CSV files (`data/raw/olist/`).

---

## 1. Table Inventory & Key Uniqueness

| File | Rows | Columns | Exact Duplicate Rows | Candidate PK | PK Duplicates |
| :--- | ---: | ---: | ---: | :--- | ---: |
| `olist_customers_dataset.csv` | 99,441 | 5 | 0 | `customer_id` | 0 |
| `olist_orders_dataset.csv` | 99,441 | 8 | 0 | `order_id` | 0 |
| `olist_order_items_dataset.csv` | 112,650 | 7 | 0 | `order_id, order_item_id` | 0 |
| `olist_order_payments_dataset.csv` | 103,886 | 5 | 0 | `order_id, payment_sequential` | 0 |
| `olist_order_reviews_dataset.csv` | 99,224 | 7 | 0 | `review_id` | 814 |
| `olist_products_dataset.csv` | 32,951 | 9 | 0 | `product_id` | 0 |
| `olist_sellers_dataset.csv` | 3,095 | 4 | 0 | `seller_id` | 0 |
| `olist_geolocation_dataset.csv` | 1,000,163 | 5 | 261,831 | `*(none)*` | N/A |
| `product_category_name_translation.csv` | 71 | 2 | 0 | `product_category_name` | 0 |

---

## 2. Missing Value Profile

| File | Column | Null Count | Null Rate (%) |
| :--- | :--- | ---: | ---: |
| `olist_orders_dataset.csv` | `order_approved_at` | 160 | 0.16% |
| `olist_orders_dataset.csv` | `order_delivered_carrier_date` | 1,783 | 1.79% |
| `olist_orders_dataset.csv` | `order_delivered_customer_date` | 2,965 | 2.98% |
| `olist_order_reviews_dataset.csv` | `review_comment_title` | 87,656 | 88.34% |
| `olist_order_reviews_dataset.csv` | `review_comment_message` | 58,247 | 58.70% |
| `olist_products_dataset.csv` | `product_category_name` | 610 | 1.85% |
| `olist_products_dataset.csv` | `product_name_lenght` | 610 | 1.85% |
| `olist_products_dataset.csv` | `product_description_lenght` | 610 | 1.85% |
| `olist_products_dataset.csv` | `product_photos_qty` | 610 | 1.85% |
| `olist_products_dataset.csv` | `product_weight_g` | 2 | 0.01% |
| `olist_products_dataset.csv` | `product_length_cm` | 2 | 0.01% |
| `olist_products_dataset.csv` | `product_height_cm` | 2 | 0.01% |
| `olist_products_dataset.csv` | `product_width_cm` | 2 | 0.01% |

---

## 3. Temporal Coverage

| File | Timestamp Column | Min Timestamp | Max Timestamp | Parse Errors |
| :--- | :--- | :--- | :--- | ---: |
| `olist_orders_dataset.csv` | `order_purchase_timestamp` | `2016-09-04 21:15:19` | `2018-10-17 17:30:18` | 0 |
| `olist_orders_dataset.csv` | `order_approved_at` | `2016-09-15 12:16:38` | `2018-09-03 17:40:06` | 0 |
| `olist_orders_dataset.csv` | `order_delivered_carrier_date` | `2016-10-08 10:34:01` | `2018-09-11 19:48:28` | 0 |
| `olist_orders_dataset.csv` | `order_delivered_customer_date` | `2016-10-11 13:46:32` | `2018-10-17 13:22:46` | 0 |
| `olist_orders_dataset.csv` | `order_estimated_delivery_date` | `2016-09-30 00:00:00` | `2018-11-12 00:00:00` | 0 |
| `olist_order_items_dataset.csv` | `shipping_limit_date` | `2016-09-19 00:15:34` | `2020-04-09 22:35:08` | 0 |
| `olist_order_reviews_dataset.csv` | `review_creation_date` | `2016-10-02 00:00:00` | `2018-08-31 00:00:00` | 0 |
| `olist_order_reviews_dataset.csv` | `review_answer_timestamp` | `2016-10-07 18:32:28` | `2018-10-29 12:27:35` | 0 |

---

## 4. Referential Integrity & Orphan Checks

| Relationship | Orphan Record Count |
| :--- | ---: |
| `orders.customer_id -> customers.customer_id` | 0 |
| `order_items.order_id -> orders.order_id` | 0 |
| `order_items.product_id -> products.product_id` | 0 |
| `order_items.seller_id -> sellers.seller_id` | 0 |
| `payments.order_id -> orders.order_id` | 0 |
| `orders` with zero matching `order_items` | 775 |
| `orders` with zero matching `payments` | 1 |

---

## 5. Domain Sanity & Chronological Checks

### Order Status Distribution
| Order Status | Order Count |
| :--- | ---: |
| `delivered` | 96,478 |
| `shipped` | 1,107 |
| `canceled` | 625 |
| `unavailable` | 609 |
| `invoiced` | 314 |
| `processing` | 301 |
| `created` | 5 |
| `approved` | 2 |

### Numeric & Category Checks
- Line items with `price <= 0`: **0**
- Line items with `freight_value < 0`: **0**
- Payment records with `payment_value <= 0`: **9**
- Untranslated non-null product categories (2): `pc_gamer`, `portateis_cozinha_e_preparadores_de_alimentos`

### Chronological Consistency Anomalies
| Anomaly Rule | Affected Orders |
| :--- | ---: |
| `approved_before_purchase` | 0 |
| `carrier_before_purchase` | 166 |
| `delivered_before_purchase` | 0 |
| `delivered_before_carrier` | 23 |

---

## 6. Key Analytical Baseline Signals

### Customer Repeat-Purchase Feasibility (CLV Guardrail)
- Total distinct `customer_unique_id`: **96,096**
- Repeat customers ($\ge 2$ orders): **2,997**
- Observed Repeat Purchase Rate: **3.12%**

### Fulfillment & Delivery Lead Time Baseline (Delivered Orders)
- Evaluated delivered orders: **96,470**
- Mean order-to-delivery lead time: **12.56 days** (median: **10.22**, std: **9.55**)
- Observed On-Time Delivery (OTD) rate (`delivered <= estimated`): **91.89%**

### Monthly Order Volume (Boundary Truncation Audit)
| Year-Month | Orders |
| :--- | ---: |
| `2016-09` | 4 |
| `2016-10` | 324 |
| `2016-12` | 1 |
| `2017-01` | 800 |
| `2017-02` | 1,780 |
| `2017-03` | 2,682 |
| `2017-04` | 2,404 |
| `2017-05` | 3,700 |
| `2017-06` | 3,245 |
| `2017-07` | 4,026 |
| `2017-08` | 4,331 |
| `2017-09` | 4,285 |
| `2017-10` | 4,631 |
| `2017-11` | 7,544 |
| `2017-12` | 5,673 |
| `2018-01` | 7,269 |
| `2018-02` | 6,728 |
| `2018-03` | 7,211 |
| `2018-04` | 6,939 |
| `2018-05` | 6,873 |
| `2018-06` | 6,167 |
| `2018-07` | 6,292 |
| `2018-08` | 6,512 |
| `2018-09` | 16 |
| `2018-10` | 4 |
