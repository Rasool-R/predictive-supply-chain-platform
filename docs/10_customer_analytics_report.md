# Customer Behavior, Segmentation & Cohort Retention Report

Observed customer analytics computed from PostgreSQL over **`2017-01-01` to `2018-08-31`** using persistent `customer_unique_id` identities.

---

## 1. CLV Feasibility & Data Guardrail Assessment

- **Unique Active Customers:** 94,703
- **Repeat Customers (>= 2 Orders):** 2,874
- **Observed Repeat Purchase Rate:** 3.03%
- **Mean Purchase Frequency:** 1.034 orders/customer
- **Predictive CLV Supported:** `False`

> **Assessment:** Observed repeat purchase rate is 3.03% (2,874 of 94,703 unique customers placed >= 2 orders; mean frequency 1.034). Because ~97.0% of customers have zero inter-purchase intervals, forward-looking predictive CLV models cannot be reliably calibrated. The platform reports observed cumulative spend (Monetary) instead of speculative CLV projections.

---

## 2. Observed RFM Segmentation Summary

| rfm_segment | customer_count | customer_share_pct | total_revenue | revenue_share_pct | avg_recency_days | avg_frequency | avg_monetary | avg_order_value |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Dormant One-Time | 36,849 | 38.91 | 5,153,214.91 | 38.32 | 395.28 | 1.00 | 139.85 | 139.85 |
| Recent High-Value One-Time | 14,687 | 15.51 | 3,936,762.49 | 29.27 | 93.92 | 1.00 | 268.04 | 268.04 |
| Mid-Recency One-Time | 18,328 | 19.35 | 2,390,635.28 | 17.77 | 221.93 | 1.00 | 130.44 | 130.44 |
| Recent Standard One-Time | 21,965 | 23.19 | 1,221,792.28 | 9.08 | 91.68 | 1.00 | 55.62 | 55.62 |
| Champions (Repeat High-Value) | 950 | 1.00 | 311,325.25 | 2.31 | 90.98 | 2.20 | 327.71 | 150.83 |
| At-Risk Repeat Buyers | 1,032 | 1.09 | 257,390.26 | 1.91 | 383.51 | 2.08 | 249.41 | 120.38 |
| Loyal Repeat Buyers | 892 | 0.94 | 178,409.21 | 1.33 | 178.64 | 2.07 | 200.01 | 96.23 |

---

## 3. Unsupervised Clustering Evaluation & Segment Profiles

### Algorithm & Cluster Count Comparison (Log-Transformed Standardized RFM Features)
| algorithm | params | n_clusters | noise_pct | silhouette_score | davies_bouldin_index | stability_ari |
| --- | --- | --- | --- | --- | --- | --- |
| K-Means | k=3 | 3 | 0.00 | 0.38 | 0.82 | 1.00 |
| Hierarchical (Ward) | k=3 | 3 | 0.00 | 0.33 | 0.95 | N/A |
| K-Means | k=4 | 4 | 0.00 | 0.40 | 0.76 | 0.98 |
| Hierarchical (Ward) | k=4 | 4 | 0.00 | 0.38 | 0.84 | N/A |
| K-Means | k=5 | 5 | 0.00 | 0.38 | 0.77 | 0.98 |
| Hierarchical (Ward) | k=5 | 5 | 0.00 | 0.36 | 0.82 | N/A |
| DBSCAN | eps=0.85, min_samples=25 | 2 | 1.23 | 0.72 | 0.38 | N/A |

### Selected K-Means Cluster Profiles (`k = 4`)
| cluster_id | cluster_label | customer_count | customer_share_pct | total_revenue | revenue_share_pct | avg_recency_days | avg_frequency | avg_monetary | avg_categories |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Multi-Order Loyalists | 2,888 | 3.05 | 750,289.67 | 5.58 | 222.72 | 2.11 | 259.80 | 2.15 |
| 2 | Lapsed Low-Spend Shoppers | 38,803 | 40.97 | 9,463,231.11 | 70.36 | 275.65 | 1.00 | 243.88 | 1.01 |
| 3 | Recent Low-Spend Shoppers | 15,445 | 16.31 | 1,561,231.59 | 11.61 | 45.58 | 1.00 | 101.08 | 1.01 |
| 0 | Lapsed Low-Spend Shoppers | 37,567 | 39.67 | 1,674,777.31 | 12.45 | 282.82 | 1.00 | 44.58 | 1.00 |

---

## 4. Monthly Acquisition Cohort Retention Matrix (%)

| cohort_month | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2017-01-01 | 100.00 | 0.40 | 0.27 | 0.13 | 0.40 | 0.13 | 0.40 | 0.13 | 0.13 |
| 2017-02-01 | 100.00 | 0.24 | 0.30 | 0.12 | 0.41 | 0.12 | 0.24 | 0.18 | 0.12 |
| 2017-03-01 | 100.00 | 0.51 | 0.35 | 0.39 | 0.35 | 0.16 | 0.16 | 0.31 | 0.35 |
| 2017-04-01 | 100.00 | 0.60 | 0.21 | 0.17 | 0.30 | 0.26 | 0.34 | 0.30 | 0.30 |
| 2017-05-01 | 100.00 | 0.48 | 0.48 | 0.40 | 0.31 | 0.34 | 0.42 | 0.14 | 0.25 |
| 2017-06-01 | 100.00 | 0.45 | 0.35 | 0.39 | 0.26 | 0.39 | 0.35 | 0.23 | 0.13 |
| 2017-07-01 | 100.00 | 0.52 | 0.34 | 0.23 | 0.29 | 0.21 | 0.31 | 0.10 | 0.18 |
| 2017-08-01 | 100.00 | 0.68 | 0.34 | 0.27 | 0.36 | 0.53 | 0.29 | 0.27 | 0.14 |
| 2017-09-01 | 100.00 | 0.69 | 0.54 | 0.29 | 0.44 | 0.22 | 0.22 | 0.24 | 0.29 |
| 2017-10-01 | 100.00 | 0.71 | 0.25 | 0.09 | 0.23 | 0.20 | 0.20 | 0.36 | 0.27 |
| 2017-11-01 | 100.00 | 0.56 | 0.39 | 0.17 | 0.20 | 0.18 | 0.11 | 0.20 | 0.12 |
| 2017-12-01 | 100.00 | 0.22 | 0.28 | 0.35 | 0.26 | 0.20 | 0.17 | 0.04 | 0.22 |
| 2018-01-01 | 100.00 | 0.33 | 0.36 | 0.29 | 0.29 | 0.16 | 0.17 | 0.23 | N/A |
| 2018-02-01 | 100.00 | 0.36 | 0.39 | 0.30 | 0.27 | 0.22 | 0.20 | N/A | N/A |
| 2018-03-01 | 100.00 | 0.40 | 0.30 | 0.29 | 0.13 | 0.12 | N/A | N/A | N/A |
| 2018-04-01 | 100.00 | 0.58 | 0.31 | 0.24 | 0.13 | N/A | N/A | N/A | N/A |
| 2018-05-01 | 100.00 | 0.52 | 0.26 | 0.20 | N/A | N/A | N/A | N/A | N/A |
| 2018-06-01 | 100.00 | 0.42 | 0.27 | N/A | N/A | N/A | N/A | N/A | N/A |
| 2018-07-01 | 100.00 | 0.52 | N/A | N/A | N/A | N/A | N/A | N/A | N/A |
| 2018-08-01 | 100.00 | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A |

---

## 5. Top 10 At-Risk Repeat Customers (Recency >= 180 Days)

| customer_unique_id | state | recency_days | frequency | monetary | avg_order_value | rfm_segment |
| --- | --- | --- | --- | --- | --- | --- |
| da122df9eeddfedc1dc1f5349a1a690c | RJ | 517.30 | 2 | 7,388.00 | 3,694.00 | At-Risk Repeat Buyers |
| 59d66d72939bc9497e19d89c61a96d5f | SP | 386.10 | 2 | 3,459.00 | 1,729.50 | At-Risk Repeat Buyers |
| 58c1b085b54c03a1f1ab5f13d64c2b1c | PE | 348.60 | 2 | 2,999.98 | 1,499.99 | At-Risk Repeat Buyers |
| d77aa95864ae5b42160937615628723a | BA | 367.10 | 2 | 2,400.00 | 1,200.00 | At-Risk Repeat Buyers |
| 86df00dc5fd68f4dd5d5945ca19f3ed6 | RS | 322.30 | 3 | 2,200.00 | 733.33 | At-Risk Repeat Buyers |
| 73601b1eec55943e90ce8d61253d5c09 | MG | 303.40 | 2 | 2,009.98 | 1,004.99 | At-Risk Repeat Buyers |
| 1da09dd64e235e7c2f29a4faff33535c | RJ | 232.50 | 3 | 1,980.28 | 660.09 | Loyal Repeat Buyers |
| 798c34ffa9047399853eab8ca7c0b9a0 | MG | 270.10 | 2 | 1,770.30 | 885.15 | Loyal Repeat Buyers |
| cef29e793e232d30250331804cdb7000 | MG | 225.20 | 3 | 1,712.72 | 570.91 | Loyal Repeat Buyers |
| a1044dd75b74fbc485b040575a14acf0 | SP | 254.00 | 2 | 1,663.00 | 831.50 | Loyal Repeat Buyers |
