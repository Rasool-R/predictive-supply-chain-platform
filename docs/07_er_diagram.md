# Entity-Relationship Diagram & Indexing Blueprint

Defines the normalized PostgreSQL relational model connecting observed Olist marketplace entities, the calendar reference dimension, and the isolated synthetic inventory layer.

---

## 1. Relational Schema Diagram (Mermaid ER)

```mermaid
erDiagram
    PRODUCT_CATEGORIES ||--o{ PRODUCTS : categorizes
    CUSTOMERS ||--o{ ORDERS : places
    ORDERS ||--o{ ORDER_ITEMS : contains
    PRODUCTS ||--o{ ORDER_ITEMS : sold_in
    SELLERS ||--o{ ORDER_ITEMS : fulfills
    ORDERS ||--o{ ORDER_PAYMENTS : paid_via
    ORDERS ||--o{ ORDER_REVIEWS : receives
    CALENDAR_DATES ||--o{ ORDERS : purchase_date

    PRODUCTS ||--o{ SYNTHETIC_INVENTORY_SNAPSHOTS : simulated_stock
    PRODUCTS ||--o{ SYNTHETIC_PURCHASE_ORDERS : simulated_replenishment
    SELLERS ||--o{ SYNTHETIC_PURCHASE_ORDERS : supplies_simulated_po

    PRODUCT_CATEGORIES {
        varchar category_name_pt PK
        varchar category_name_en
    }

    GEOLOCATION_ZIP_PREFIXES {
        varchar zip_code_prefix PK
        double latitude
        double longitude
        varchar city
        char state
    }

    CUSTOMERS {
        varchar customer_id PK
        varchar customer_unique_id
        varchar zip_code_prefix
        varchar city
        char state
    }

    SELLERS {
        varchar seller_id PK
        varchar zip_code_prefix
        varchar city
        char state
    }

    PRODUCTS {
        varchar product_id PK
        varchar category_name_pt FK
        int product_name_length
        int product_description_length
        int product_photos_qty
        numeric product_weight_g
        numeric product_length_cm
        numeric product_height_cm
        numeric product_width_cm
    }

    ORDERS {
        varchar order_id PK
        varchar customer_id FK
        varchar order_status
        timestamp order_purchase_timestamp
        timestamp order_approved_at
        timestamp order_delivered_carrier_date
        timestamp order_delivered_customer_date
        timestamp order_estimated_delivery_date
        numeric delivery_lead_time_days
        numeric delivery_delay_days
        boolean has_chronology_anomaly
    }

    ORDER_ITEMS {
        varchar order_id PK,FK
        int order_item_id PK
        varchar product_id FK
        varchar seller_id FK
        timestamp shipping_limit_date
        numeric price
        numeric freight_value
    }

    ORDER_PAYMENTS {
        varchar order_id PK,FK
        int payment_sequential PK
        varchar payment_type
        int payment_installments
        numeric payment_value
    }

    ORDER_REVIEWS {
        varchar review_id PK
        varchar order_id PK,FK
        smallint review_score
        text review_comment_title
        text review_comment_message
        timestamp review_creation_date
        timestamp review_answer_timestamp
    }

    CALENDAR_DATES {
        date calendar_date PK
        smallint year
        smallint quarter
        smallint month
        smallint week_of_year
        smallint day_of_month
        smallint day_of_week
        boolean is_weekend
        boolean is_holiday
        varchar holiday_name
    }

    SYNTHETIC_INVENTORY_SNAPSHOTS {
        date snapshot_date PK
        varchar product_id PK,FK
        int on_hand_qty
        int incoming_qty
        int reserved_qty
        varchar data_source_type
    }

    SYNTHETIC_PURCHASE_ORDERS {
        varchar po_id PK
        varchar product_id FK
        varchar seller_id FK
        date ordered_at
        date expected_arrival_at
        date received_at
        int ordered_qty
        varchar status
        varchar data_source_type
    }
```

## 2. Key Cardinality & Design Decisions

1. **Order-to-Customer Identity Separation (`customer_id` vs. `customer_unique_id`):**
   - In Olist, `customers.customer_id` has a 1:1 relationship with `orders.order_id` (99,441 rows each), whereas `customer_unique_id` (96,096 distinct values) identifies the true returning individual.
   - `orders.customer_id` maintains strict FK integrity to `customers.customer_id`, while `customers.customer_unique_id` is indexed for RFM, repeat-purchase, and cohort queries.
2. **Composite Primary Key on `order_reviews`:**
   - Raw profiling detected 814 duplicate `review_id` values across multi-order reviews. Using `(review_id, order_id)` preserves every valid order-review link without key violations.
3. **Geolocation Decoupling:**
   - `geolocation_zip_prefixes` is stored as a deduplicated lookup table rather than enforced as a hard FK from `customers`/`sellers`, preventing ingestion failures if a rare customer or seller ZIP prefix is absent from the geolocation export.
4. **Strict Separation of Real vs. Synthetic Supply Chain Data:**
   - `synthetic_inventory_snapshots` and `synthetic_purchase_orders` reference real `products` and `sellers` via FKs while remaining physically isolated from observed sales tables and constrained to `data_source_type = 'synthetic_simulation'`.

---

## 3. Recommended PostgreSQL Indexes

| Table | Index Name | Columns | Primary Query Workload |
| :--- | :--- | :--- | :--- |
| `orders` | `idx_orders_purchase_ts_status` | `(order_purchase_timestamp, order_status)` | Time-series sales trends, forecasting extraction, date-range filters |
| `orders` | `idx_orders_customer_id` | `(customer_id)` | Customer order joins |
| `customers` | `idx_customers_unique_id` | `(customer_unique_id)` | RFM, repeat purchase, cohort retention |
| `customers` | `idx_customers_state` | `(state)` | Regional sales breakdown |
| `order_items` | `idx_order_items_product_id` | `(product_id)` | Product-level revenue ranking & demand aggregation |
| `order_items` | `idx_order_items_seller_id` | `(seller_id)` | Supplier performance & lead-time aggregation |
| `products` | `idx_products_category` | `(category_name_pt)` | Category-level sales & forecasting queries |
| `order_reviews` | `idx_order_reviews_order_id` | `(order_id)` | Order-to-review lookups |
| `synthetic_inventory_snapshots` | `idx_syn_inv_product_date` | `(product_id, snapshot_date DESC)` | Latest on-hand stock & DIO lookups |
| `synthetic_purchase_orders` | `idx_syn_po_product_status` | `(product_id, status)` | Incoming replenishment calculations |