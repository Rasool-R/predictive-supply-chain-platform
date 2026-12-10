# Anomaly Detection & False-Positive Evaluation Report

Unsupervised monitoring across three operational domains: **daily demand shifts** (causal rolling Z-score + IQR), **abnormal order patterns** (multivariate Isolation Forest), and **abrupt inventory movements** (robust MAD Z-score on isolated synthetic snapshots).

> **Operational Governance:** Statistical anomalies are surfaced strictly as **investigation triggers** (`investigation_trigger`). Because ground-truth fraud/incident labels do not exist in Olist, alerts require human or business-rule triage and are never classified automatically as confirmed operational failures.

---

## 1. Detection Overview

| Domain | Method | Provenance | Total Alerts | High Severity |
| :--- | :--- | :--- | ---: | ---: |
| Daily Demand Shifts | Causal Rolling Z-Score + IQR (`z>=3.0`) | `observed_real` | 164 | 70 |
| Order Patterns | Isolation Forest (`contamination=0.01`) | `observed_real` | 980 | 98 |
| Inventory Movements | Robust MAD Z-Score (`z>=2.8, |delta|>=8`) | `synthetic_simulation` | 2 | 2 |

---

## 2. False-Positive & Threshold Sensitivity Analysis (Daily Demand)

Evaluating alert volume and overlap with known calendar events (Brazilian national holidays and the Black Friday promotional window) helps quantify expected benign spikes:

| z_threshold | total_alerts | alert_rate_pct | spikes | drops | known_event_alerts | likely_benign_event_share_pct |
| --- | --- | --- | --- | --- | --- | --- |
| 2.50 | 250 | 3.16 | 243 | 7 | 23 | 9.20 |
| 3.00 | 164 | 2.08 | 162 | 2 | 20 | 12.20 |
| 3.50 | 101 | 1.28 | 101 | 0 | 19 | 18.81 |
| 4.00 | 69 | 0.87 | 69 | 0 | 16 | 23.19 |

### Top 12 Daily Demand Investigation Triggers (`z >= 3.0`)
| date | series_id | demand | expected_baseline | z_score | anomaly_type | severity | triage_context |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2017-11-24 | bed_bath_table | 195.00 | 20.11 | 24.43 | demand_spike | HIGH | known_holiday_or_retail_event_likely_benign |
| 2017-11-24 | ALL_MARKETPLACE | 1,366.00 | 194.07 | 24.39 | demand_spike | HIGH | known_holiday_or_retail_event_likely_benign |
| 2017-11-24 | telephony | 79.00 | 7.89 | 21.99 | demand_spike | HIGH | known_holiday_or_retail_event_likely_benign |
| 2017-11-24 | sports_leisure | 91.00 | 14.32 | 17.39 | demand_spike | HIGH | known_holiday_or_retail_event_likely_benign |
| 2017-11-24 | garden_tools | 102.00 | 11.36 | 16.43 | demand_spike | HIGH | known_holiday_or_retail_event_likely_benign |
| 2017-11-24 | health_beauty | 89.00 | 12.75 | 16.11 | demand_spike | HIGH | known_holiday_or_retail_event_likely_benign |
| 2017-11-24 | toys | 73.00 | 9.11 | 14.93 | demand_spike | HIGH | known_holiday_or_retail_event_likely_benign |
| 2017-11-24 | furniture_decor | 136.00 | 16.89 | 14.15 | demand_spike | HIGH | known_holiday_or_retail_event_likely_benign |
| 2017-11-24 | watches_gifts | 75.00 | 12.18 | 13.16 | demand_spike | HIGH | known_holiday_or_retail_event_likely_benign |
| 2017-11-24 | auto | 46.00 | 5.57 | 12.59 | demand_spike | HIGH | known_holiday_or_retail_event_likely_benign |
| 2017-11-24 | computers_accessories | 71.00 | 12.25 | 11.91 | demand_spike | HIGH | known_holiday_or_retail_event_likely_benign |
| 2017-05-09 | computers_accessories | 30.00 | 5.54 | 10.40 | demand_spike | HIGH | unexplained_shift_requires_investigation |

---

## 3. Multivariate Order Pattern Anomalies (Isolation Forest)

- **Evaluated Orders:** 97,905
- **Flagged Investigation Triggers:** 980 (1.00%)
- **Overlap with Flagged Chronology Anomalies:** 4

### Primary Feature Drivers Behind Flagged Orders
| primary_driver | flagged_orders | avg_order_revenue | avg_item_count | avg_lead_time_days |
| --- | --- | --- | --- | --- |
| item_count | 699 | 490.36 | 5.01 | 13.72 |
| freight_ratio | 170 | 19.89 | 1.59 | 19.21 |
| total_freight | 87 | 797.01 | 2.24 | 23.42 |
| order_revenue | 17 | 2,493.23 | 1.65 | 21.10 |
| delivery_lead_time_days | 7 | 1,002.84 | 1.29 | 83.58 |

### Top 10 Highest-Score Order Investigation Triggers
| order_id | order_date | customer_state | order_revenue | total_freight | item_count | delivery_lead_time_days | anomaly_score | primary_driver | severity |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| cf4659487be50c0c317cff3564c4a840 | 2018-07-02 | PB | 1,050.00 | 1,794.96 | 6 | 13.77 | 0.11 | total_freight | HIGH |
| 71dab1155600756af6de79de92e712e3 | 2018-02-01 | BA | 1,361.89 | 626.64 | 11 | 39.02 | 0.11 | item_count | HIGH |
| 3f744e5030fb02e02651eb31d5204878 | 2018-07-31 | RS | 35.40 | 109.38 | 6 | 7.36 | 0.10 | item_count | HIGH |
| 2455cbeb73fd04b170ca2504662f95ce | 2017-06-20 | PR | 419.40 | 1,002.29 | 6 | 10.00 | 0.10 | item_count | HIGH |
| e928cc82f61f2dcab3ad58d6e7200224 | 2017-03-05 | MG | 60.00 | 124.80 | 6 | 4.76 | 0.10 | item_count | HIGH |
| 777c67eab7c0712ccde8ffbb22715adb | 2017-02-26 | RS | 53.40 | 93.90 | 6 | 40.06 | 0.10 | item_count | HIGH |
| c471a28c25283860362c67c0a1cd1694 | 2018-01-19 | RJ | 28.68 | 94.74 | 6 | 7.98 | 0.10 | item_count | HIGH |
| 03caa2c082116e1d31e67e9ae3700499 | 2017-09-29 | RJ | 13,440.00 | 224.08 | 8 | 18.12 | 0.10 | item_count | HIGH |
| 8272b63d03f5f79c56e9e4120aec44ef | 2017-07-16 | SP | 31.80 | 164.37 | 21 | 14.99 | 0.10 | item_count | HIGH |
| 53cbc02ffe278ca84b6f4920d9d3ecd5 | 2018-03-01 | SP | 1,995.00 | 281.10 | 5 | 33.72 | 0.10 | item_count | HIGH |

---

## 4. Inventory Movement Anomalies (`synthetic_simulation`)

| snapshot_date | product_id | category | prev_on_hand | on_hand_qty | stock_delta | robust_z | anomaly_type | severity |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2018-08-27 | 2b4609f8948be18874494203496bc318 | health_beauty | 5.00 | 13 | 8.00 | 5.15 | abrupt_stock_replenishment_jump | HIGH |
| 2018-08-27 | d1c427060a0f73f6b889a5c7c61f2ac4 | computers_accessories | 9.00 | 21 | 12.00 | 5.11 | abrupt_stock_replenishment_jump | HIGH |
