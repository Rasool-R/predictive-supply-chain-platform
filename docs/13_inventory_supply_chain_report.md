# Inventory & Supply Chain Intelligence Report

Combines **observed real seller fulfillment metrics** (`observed_real`), multi-horizon demand forecasts, and **isolated synthetic warehouse stock snapshots** (`synthetic_simulation`) into transparent, explainable inventory decisions.

> **Data Provenance Notice:** Supplier lead times, delivery delays, and On-Time Delivery (OTD) rates are computed directly from real Olist orders. Because Olist lacks warehouse stock ledgers, on-hand stock and purchase order quantities are generated inside isolated `synthetic_*` tables and explicitly tagged `synthetic_simulation`.

---

## 1. Supplier Network Performance Summary (`observed_real`)

| Metric | Observed Value |
| :--- | ---: |
| Evaluated Active Suppliers (>= 20 Delivered Orders) | 803 |
| Total Delivered Orders Covered | 85,721 |
| Order-Weighted On-Time Delivery (OTD) Rate (%) | 92.02% |
| Order-Weighted Mean Lead Time (Days) | 12.57 |
| Order-Weighted Lead Time Std Dev (Days) | 8.67 |
| High-Risk Suppliers | 101 |
| Medium-Risk Suppliers | 292 |
| Low-Risk Suppliers | 410 |

### Top 10 Highest-Volume Suppliers
| seller_id | seller_state | delivered_orders | avg_lead_time_days | std_lead_time_days | otd_rate_pct | risk_tier |
| --- | --- | --- | --- | --- | --- | --- |
| 6560211a19b47992c3666cc44a7e94c0 | SP | 1,819 | 9.63 | 7.57 | 93.62 | LOW |
| 4a3ca9315b744ce9f8e9374361493884 | SP | 1,772 | 14.49 | 9.40 | 89.00 | MEDIUM |
| cc419e0650a3c5ba77189a1882b7556a | SP | 1,651 | 11.59 | 8.16 | 93.88 | LOW |
| 1f50f920176fa81dab994f9023523100 | SP | 1,399 | 15.81 | 9.72 | 89.42 | MEDIUM |
| da8622b14eb17ae2831f4ac5b9dab84a | SP | 1,311 | 11.19 | 9.69 | 92.37 | MEDIUM |
| 955fee9216a65b617aa5c0531780ce60 | SP | 1,261 | 10.77 | 8.39 | 92.23 | LOW |
| 7a67c85e85bb2ce8582c35f2203ad736 | SP | 1,145 | 11.20 | 9.59 | 94.06 | LOW |
| ea8482cd71df3c1969d7b9473ff13abc | SP | 1,132 | 13.32 | 9.20 | 89.58 | MEDIUM |
| 4869f7a5dfa277a7dca6462dcf3b52b2 | SP | 1,124 | 15.06 | 9.51 | 88.43 | MEDIUM |
| 3d871de0142ce09b7081e2b9d1733cb1 | SP | 1,064 | 13.51 | 9.16 | 94.08 | MEDIUM |

### Top 10 Highest-Risk Suppliers
| seller_id | seller_state | delivered_orders | avg_lead_time_days | std_lead_time_days | otd_rate_pct | risk_score | risk_tier |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2a1348e9addc1af5aaa619b1a3679d6b | MG | 48 | 27.31 | 42.24 | 72.92 | 100.00 | HIGH |
| 054694fa03fe82cec4b7551487331d74 | SP | 20 | 30.79 | 39.09 | 70.00 | 100.00 | HIGH |
| 54965bbe3e4f07ae045b90b0b8541f52 | PR | 73 | 26.17 | 19.33 | 69.86 | 98.12 | HIGH |
| ad781527c93d00d89a11eecd9dcad7c1 | SP | 38 | 25.50 | 17.06 | 68.42 | 94.74 | HIGH |
| 7f152321c60a266edc53af1925ef96c1 | SC | 20 | 23.47 | 19.11 | 70.00 | 93.42 | HIGH |
| 66e0557ecc2b4dbea057e93f215f68d8 | SP | 30 | 31.73 | 13.68 | 73.33 | 89.96 | HIGH |
| 712e6ed8aa4aa1fa65dab41fed5737e4 | SC | 77 | 24.69 | 20.99 | 77.92 | 87.13 | HIGH |
| f08c008c8a8d31417763738a1788a2a8 | PR | 20 | 19.36 | 29.22 | 85.00 | 84.98 | HIGH |
| 821fb029fc6e495ca4f08a35d51e53a5 | SP | 24 | 16.79 | 12.80 | 62.50 | 82.03 | HIGH |
| f76a3b1349b6df1ee875d1f3fa4340f0 | SP | 24 | 17.02 | 11.78 | 62.50 | 80.34 | HIGH |

---

## 2. Inventory Risk & Planning Overview (`synthetic_simulation` + Forecasts)

| Metric | Value |
| :--- | ---: |
| Evaluation Snapshot Date | `2018-08-31` |
| Tracked High-Velocity SKUs | 100 |
| Demand Forecast Source | `PatchTST` |
| Total On-Hand Units (Simulated) | 1,268 |
| Total Incoming Units (Simulated POs) | 85 |
| Average Days of Supply | 128.12 |
| Average DIO (Days) | 126.58 |
| Average Annualized Unit Turnover | 54.29x |
| Average 30-Day Stockout Rate (%) | 11.90% |
| High Stockout Risk SKUs | 20 |
| Medium Stockout Risk SKUs | 16 |
| High Overstock Risk SKUs | 42 |
| `REORDER` Recommendations | 36 |
| `REDUCE_ORDER` Recommendations | 42 |
| `HOLD` Recommendations | 22 |
| Total Recommended Replenishment Units | 437 |

### Top 10 Priority Reorder SKUs
| product_id | category | on_hand_qty | incoming_qty | expected_daily_demand | safety_stock | reorder_point | stockout_risk | recommended_order_qty |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 19c91ef95d509ea33eda93495c4d3481 | health_beauty | 6 | 6 | 1.15 | 19.37 | 39.68 | HIGH | 44 |
| e7cc48a9daff5436f63d3aad9426f28b | telephony | 5 | 6 | 1.17 | 20.39 | 36.07 | HIGH | 43 |
| a92930c327948861c015c919a0bcb4a8 | watches_gifts | 6 | 0 | 1.00 | 14.35 | 23.90 | HIGH | 34 |
| 3fbc0ef745950c7932d5f2a446189725 | health_beauty | 6 | 6 | 0.85 | 15.57 | 30.62 | HIGH | 31 |
| a62e25e09e05e6faf31d90c6ec1aa3d1 | watches_gifts | 0 | 2 | 0.41 | 8.73 | 14.71 | HIGH | 19 |
| 595fac2a385ac33a80bd5114aec74eb8 | perfumery | 0 | 2 | 0.40 | 8.10 | 13.12 | HIGH | 17 |
| 18b0e642cbae7251e60a64aa07dd9eb9 | computers_accessories | 6 | 0 | 0.44 | 7.77 | 14.27 | HIGH | 16 |
| 6cdd53843498f92890544667809f1595 | health_beauty | 0 | 2 | 0.33 | 7.74 | 12.95 | HIGH | 16 |
| d017a2151d543a9885604dc62a3d9dcc | fashion_bags_accessories | 0 | 2 | 0.43 | 6.68 | 10.81 | HIGH | 15 |
| e53e557d5a159f5aa2c5e995dfdf244b | computers_accessories | 1 | 0 | 0.19 | 4.98 | 8.39 | HIGH | 12 |

### Top 10 Overstocked SKUs
| product_id | category | on_hand_qty | expected_daily_demand | reorder_point | days_of_supply | annualized_turnover | overstock_risk | recommended_action |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| b5e13c9a353102f79c6206ff5cb61a50 | toys | 38 | 0.05 | 1.75 | 760.00 | 0.00 | HIGH | REDUCE_ORDER |
| 6c3effec7c8ddba466d4f03f982c7aa3 | consoles_games | 36 | 0.05 | 1.49 | 720.00 | 0.00 | HIGH | REDUCE_ORDER |
| f1c7f353075ce59d8a6f3cf58f419c9c | bed_bath_table | 35 | 0.05 | 1.14 | 700.00 | 0.00 | HIGH | REDUCE_ORDER |
| 7a10781637204d8d10485c71a6108a2e | watches_gifts | 32 | 0.05 | 1.60 | 640.00 | 0.00 | HIGH | REDUCE_ORDER |
| 2948658cb6abc82847412be7201bfc4c | health_beauty | 31 | 0.05 | 2.72 | 584.80 | 0.00 | HIGH | REDUCE_ORDER |
| a50acd33ba7a8da8e9db65094fa990a4 | auto | 27 | 0.05 | 1.42 | 540.00 | 0.00 | HIGH | REDUCE_ORDER |
| 368c6c730842d78016ad823897a372db | garden_tools | 91 | 0.19 | 8.05 | 478.20 | 0.65 | HIGH | REDUCE_ORDER |
| aca2eb7d00ea1a7b8ebd4e68314663af | furniture_decor | 34 | 0.08 | 2.87 | 413.30 | 1.05 | HIGH | REDUCE_ORDER |
| 0a57f7d2c983bcf8188589a5fea4a8da | watches_gifts | 26 | 0.09 | 4.51 | 294.30 | 0.00 | HIGH | REDUCE_ORDER |
| cac9e5692471a0700418aa3400b9b2b1 | baby | 33 | 0.12 | 5.25 | 270.00 | 1.09 | HIGH | REDUCE_ORDER |

---

## 3. Sample Explainable Recommendation Audit Payload

```json
{
  "product_id": "06edb72f1e0c64b14c5b79353f7abea3",
  "category": "bed_bath_table",
  "evaluation_date": "2018-08-31",
  "data_provenance": "synthetic_simulation",
  "inventory_position": {
    "on_hand_qty": 9,
    "incoming_qty": 0,
    "reserved_qty": 2,
    "net_inventory_position": 7
  },
  "forecast_summary": {
    "model_name": "PatchTST (SKU share=0.0104)",
    "expected_daily_demand": 0.2381,
    "demand_std_daily": 0.5588,
    "expected_lead_time_consumption": 3.38,
    "horizon_days": 28
  },
  "lead_time_summary": {
    "avg_lead_time_days": 14.19,
    "lead_time_std_days": 8.49,
    "target_service_level": 0.95
  },
  "computed_thresholds": {
    "safety_stock": 4.8,
    "reorder_point": 8.18,
    "days_of_supply": 37.8,
    "dio_days": 28.0,
    "annualized_turnover": 14.6,
    "stockout_rate_30d_pct": 0.0
  },
  "risk_classification": {
    "stockout_risk": "MEDIUM",
    "overstock_risk": "LOW"
  },
  "recommended_action": "REORDER",
  "recommended_order_qty": 5,
  "explanation": "Inventory position (7 units = 9 on-hand + 0 incoming - 2 reserved) is at or below Reorder Point (8.2 units = 3.4 lead-time demand + 4.8 safety stock at 95% service level). Recommend ordering 5 units to reach target stock (11.5 units).",
  "policy_assumptions": {
    "service_level": 0.95,
    "review_cycle_days": 14,
    "overstock_high_dos_days": 90.0,
    "overstock_medium_dos_days": 60.0,
    "overstock_rop_multiplier": 2.5
  }
}
```
