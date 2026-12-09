# Exploratory Data Analysis & Business Analytics Report

SQL-backed descriptive analytics computed directly from PostgreSQL over the continuous active window **`2017-01-01` to `2018-08-31`** (excluding `canceled` and `unavailable` orders).

---

## 1. Executive Sales Overview

| KPI | Observed Value |
| :--- | ---: |
| Net Revenue (BRL) | 13,449,529.68 |
| Total Freight (BRL) | 2,234,177.06 |
| Gross Order Value / GMV (BRL) | 15,683,706.74 |
| Valid Orders | 97,905 |
| Units Sold | 111,752 |
| Unique Active Customers | 94,703 |
| Active Products (SKUs) | 32,578 |
| Average Order Value (AOV, BRL) | 137.37 |
| Average Units per Order | 1.14 |

---

## 2. Monthly Revenue & Order Trends

| period_start | net_revenue | gmv | order_count | unit_volume | aov | revenue_growth_pct | order_growth_pct |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2017-01-01 | 120,098.27 | 136,943.46 | 787 | 953 | 152.60 | N/A | N/A |
| 2017-02-01 | 244,959.35 | 283,561.69 | 1,718 | 1,936 | 142.58 | 103.97 | 118.30 |
| 2017-03-01 | 368,341.32 | 425,617.96 | 2,617 | 2,975 | 140.75 | 50.37 | 52.33 |
| 2017-04-01 | 353,842.98 | 405,848.61 | 2,377 | 2,660 | 148.86 | -3.94 | -9.17 |
| 2017-05-01 | 503,159.19 | 582,710.83 | 3,640 | 4,106 | 138.23 | 42.20 | 53.13 |
| 2017-06-01 | 429,916.61 | 499,652.24 | 3,205 | 3,571 | 134.14 | -14.56 | -11.95 |
| 2017-07-01 | 492,287.30 | 578,753.73 | 3,946 | 4,493 | 124.76 | 14.51 | 23.12 |
| 2017-08-01 | 568,245.79 | 661,903.52 | 4,272 | 4,882 | 133.02 | 15.43 | 8.26 |
| 2017-09-01 | 621,415.91 | 717,102.72 | 4,227 | 4,815 | 147.01 | 9.36 | -1.05 |
| 2017-10-01 | 660,179.62 | 764,756.03 | 4,547 | 5,300 | 145.19 | 6.24 | 7.57 |
| 2017-11-01 | 1,003,862.14 | 1,172,191.68 | 7,421 | 8,626 | 135.27 | 52.06 | 63.21 |
| 2017-12-01 | 742,183.79 | 861,526.77 | 5,618 | 6,300 | 132.11 | -26.07 | -24.30 |
| 2018-01-01 | 945,456.29 | 1,101,920.01 | 7,187 | 8,173 | 131.55 | 27.39 | 27.93 |
| 2018-02-01 | 837,895.43 | 979,486.16 | 6,624 | 7,597 | 126.49 | -11.38 | -7.83 |
| 2018-03-01 | 981,051.06 | 1,152,656.99 | 7,168 | 8,195 | 136.87 | 17.09 | 8.21 |
| 2018-04-01 | 993,592.98 | 1,156,248.89 | 6,919 | 7,957 | 143.60 | 1.28 | -3.47 |
| 2018-05-01 | 992,871.75 | 1,145,686.46 | 6,833 | 7,898 | 145.31 | -0.07 | -1.24 |
| 2018-06-01 | 863,265.53 | 1,020,381.90 | 6,145 | 7,060 | 140.48 | -13.05 | -10.07 |
| 2018-07-01 | 878,044.27 | 1,039,783.58 | 6,233 | 7,039 | 140.87 | 1.71 | 1.43 |
| 2018-08-01 | 848,860.10 | 996,973.51 | 6,421 | 7,216 | 132.20 | -3.32 | 3.02 |

---

## 3. Seasonality Patterns

### Day-of-Week Profile
| day_name | avg_daily_revenue | avg_daily_orders | avg_daily_units |
| --- | --- | --- | --- |
| Mon | 25,352.59 | 183.14 | 209.66 |
| Tue | 24,757.65 | 180.46 | 207.82 |
| Wed | 24,055.88 | 175.99 | 200.71 |
| Thu | 22,868.69 | 166.94 | 191.44 |
| Fri | 22,356.62 | 159.82 | 183.06 |
| Sat | 17,306.45 | 124.71 | 140.36 |
| Sun | 18,093.34 | 135.72 | 153.08 |

### Holiday vs. Regular Days
| is_holiday | avg_daily_revenue | avg_daily_orders | avg_daily_units | days_observed |
| --- | --- | --- | --- | --- |
| 0 | 22,102.63 | 160.65 | 183.34 | 588 |
| 1 | 22,659.16 | 172.10 | 197.55 | 20 |

---

## 4. Top 15 Categories (Revenue Contribution & Half-Period Growth)

| category | net_revenue | order_count | unit_volume | revenue_share_pct | cumulative_share_pct | half_period_growth_pct |
| --- | --- | --- | --- | --- | --- | --- |
| health_beauty | 1,251,145.54 | 8,757 | 9,585 | 9.30 | 9.30 | 167.32 |
| watches_gifts | 1,194,824.97 | 5,599 | 5,965 | 8.88 | 18.19 | 176.58 |
| bed_bath_table | 1,035,485.07 | 9,394 | 11,089 | 7.70 | 25.89 | 90.25 |
| sports_leisure | 977,728.77 | 7,656 | 8,573 | 7.27 | 33.15 | 103.24 |
| computers_accessories | 902,922.70 | 6,636 | 7,760 | 6.71 | 39.87 | 112.93 |
| furniture_decor | 721,584.27 | 6,373 | 8,229 | 5.37 | 45.23 | 100.51 |
| housewares | 625,538.73 | 5,838 | 6,903 | 4.65 | 49.88 | 174.61 |
| cool_stuff | 619,724.39 | 3,609 | 3,772 | 4.61 | 54.49 | 10.74 |
| auto | 585,177.48 | 3,863 | 4,195 | 4.35 | 58.84 | 157.04 |
| garden_tools | 479,650.06 | 3,500 | 4,323 | 3.57 | 62.41 | 50.68 |
| toys | 475,702.04 | 3,833 | 4,059 | 3.54 | 65.95 | 57.73 |
| baby | 408,941.03 | 2,859 | 3,032 | 3.04 | 68.99 | 170.23 |
| perfumery | 391,770.21 | 3,120 | 3,373 | 2.91 | 71.90 | 54.07 |
| telephony | 322,082.46 | 4,175 | 4,518 | 2.39 | 74.29 | 118.20 |
| office_furniture | 272,279.82 | 1,266 | 1,684 | 2.02 | 76.32 | 65.30 |

---

## 5. Top 10 Products by Net Revenue

| product_id | category | net_revenue | order_count | unit_volume | avg_price | revenue_share_pct |
| --- | --- | --- | --- | --- | --- | --- |
| bb50f2e236e5eea0100680137654686c | health_beauty | 63,885.00 | 187 | 195 | 327.62 | 0.47 |
| 6cdd53843498f92890544667809f1595 | health_beauty | 54,730.20 | 151 | 156 | 350.83 | 0.41 |
| d6160fb7873f184099d9bc95e30376af | computers | 48,899.34 | 35 | 35 | 1,397.12 | 0.36 |
| d1c427060a0f73f6b889a5c7c61f2ac4 | computers_accessories | 46,916.51 | 321 | 341 | 137.59 | 0.35 |
| 99a4788cb24856965c36a24e339b6058 | bed_bath_table | 42,938.66 | 466 | 487 | 88.17 | 0.32 |
| 3dd2a17168ec895c781a9191c1e95ad7 | computers_accessories | 41,082.60 | 255 | 274 | 149.94 | 0.31 |
| 25c38557cf793876c5abdd5931f922db | baby | 38,907.32 | 38 | 38 | 1,023.88 | 0.29 |
| 5f504b3a1c75b73d6151be81eb05bdc9 | cool_stuff | 37,733.90 | 63 | 63 | 598.95 | 0.28 |
| 53b36df67ebb7c41585e8d54d6772e08 | watches_gifts | 37,683.42 | 306 | 323 | 116.67 | 0.28 |
| aca2eb7d00ea1a7b8ebd4e68314663af | furniture_decor | 37,608.90 | 431 | 527 | 71.36 | 0.28 |

---

## 6. Top 10 Brazilian States (Regional Sales & Fulfillment)

| state | net_revenue | order_count | aov | revenue_share_pct | avg_lead_time_days | otd_rate_pct |
| --- | --- | --- | --- | --- | --- | --- |
| SP | 5,150,778.70 | 41,021 | 125.56 | 38.30 | 8.70 | 94.23 |
| RJ | 1,802,436.24 | 12,654 | 142.44 | 13.40 | 15.13 | 86.99 |
| MG | 1,568,855.98 | 11,457 | 136.93 | 11.66 | 11.96 | 94.55 |
| RS | 739,357.46 | 5,395 | 137.04 | 5.50 | 15.18 | 93.12 |
| PR | 674,867.55 | 4,962 | 136.01 | 5.02 | 11.93 | 95.19 |
| SC | 516,340.22 | 3,590 | 143.83 | 3.84 | 14.98 | 90.35 |
| BA | 506,214.78 | 3,340 | 151.56 | 3.76 | 19.25 | 86.33 |
| DF | 299,842.68 | 2,114 | 141.84 | 2.23 | 12.92 | 92.54 |
| GO | 286,886.07 | 1,990 | 144.16 | 2.13 | 15.41 | 92.20 |
| ES | 272,614.34 | 2,014 | 135.36 | 2.03 | 15.64 | 87.76 |

---

## 7. Customer Purchase Frequency Distribution

| frequency_bucket | customer_count | avg_spend | customer_share_pct |
| --- | --- | --- | --- |
| 1 order | 91,829 | 138.33 | 96.97 |
| 2 orders | 2,639 | 245.44 | 2.79 |
| 3 orders | 187 | 363.67 | 0.20 |
| 4+ orders | 48 | 654.03 | 0.05 |

---

## 8. Fulfillment & Supplier Delivery Reliability

| Metric | Observed Value |
| :--- | ---: |
| Delivered Orders Evaluated | 96,203 |
| Mean Delivery Lead Time (Days) | 12.54 |
| Median Delivery Lead Time (Days) | 10.21 |
| 90th Percentile Lead Time (Days) | 23.06 |
| Lead Time Std Dev (Days) | 9.53 |
| On-Time Delivery (OTD) Rate (%) | 91.88% |
| Average Delay When Late (Days) | 9.56 |
| Flagged Chronology Anomalies | 184 |

### Top 10 Sellers (>= 50 Orders)
| seller_id | seller_state | net_revenue | order_count | unit_volume | avg_lead_time_days | std_lead_time_days | otd_rate_pct |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 4869f7a5dfa277a7dca6462dcf3b52b2 | SP | 229,237.63 | 1,131 | 1,155 | 15.01 | 9.54 | 88.41 |
| 53243585a1d6dc2643021fd1853d8905 | BA | 222,776.05 | 358 | 410 | 13.37 | 6.87 | 96.00 |
| 4a3ca9315b744ce9f8e9374361493884 | SP | 200,326.12 | 1,804 | 1,985 | 14.42 | 9.33 | 89.02 |
| fa1c13f2614d7b5c4749cbc52fecda94 | SP | 192,842.13 | 584 | 585 | 13.34 | 9.86 | 89.81 |
| 7c67e1448b00f6e969d365cea6b010ab | SP | 187,923.89 | 982 | 1,364 | 22.39 | 12.02 | 90.41 |
| 7e93a43ef30c4f03f38b393420bc753a | SP | 171,184.88 | 331 | 335 | 11.34 | 12.80 | 94.39 |
| da8622b14eb17ae2831f4ac5b9dab84a | SP | 160,236.57 | 1,314 | 1,551 | 11.17 | 9.41 | 92.70 |
| 7a67c85e85bb2ce8582c35f2203ad736 | SP | 141,715.54 | 1,159 | 1,170 | 11.17 | 9.56 | 94.11 |
| 1025f0e2d44d7041d6cf58b6550e0bfa | SP | 138,968.55 | 915 | 1,428 | 12.05 | 7.84 | 90.77 |
| 955fee9216a65b617aa5c0531780ce60 | SP | 135,159.70 | 1,286 | 1,498 | 10.74 | 8.20 | 91.92 |

---

## 9. Demand Sparsity Profile (Forecasting Granularity Evidence)

| Indicator | Count |
| :--- | ---: |
| Total Active SKUs | 32,578 |
| SKUs with >= 50 Units Sold | 174 |
| SKUs with >= 100 Units Sold | 57 |
| Median Active Selling Days per SKU | 1.0 |
| Total Active Categories | 74 |
| Categories with >= 1,000 Units Sold | 22 |
| Categories with >= 300 Active Days | 26 |
