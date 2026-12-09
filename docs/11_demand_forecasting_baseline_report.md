# Demand Forecasting Foundation & Walk-Forward Evaluation Report

Chronological rolling-origin validation (`horizon = 28 days`, `4 folds`, `14-day step`) comparing statistical baselines against leakage-free Random Forest and XGBoost models.

- **Evaluated Cutoffs:** `2018-06-22`, `2018-07-06`, `2018-07-20`, `2018-08-03`
- **Series Evaluated:** `ALL_MARKETPLACE` + Top 12 Product Categories (13 series)

---

## 1. Category-Level Multi-Horizon Benchmark (12 Top Categories)

| model_name | mae | rmse | wape_pct | mase | bias_pct | picp_90_pct |
| --- | --- | --- | --- | --- | --- | --- |
| ExponentialSmoothing_7d | 5.68 | 7.86 | 40.72 | 1.13 | 3.96 | N/A |
| XGBoost | 5.78 | 7.90 | 41.43 | 1.15 | -2.27 | 76.64 |
| RandomForest | 5.88 | 8.10 | 42.16 | 1.18 | 6.48 | 70.39 |
| MovingAverage_14d | 6.23 | 8.34 | 44.66 | 1.23 | -1.56 | N/A |
| SeasonalNaive_7d | 6.58 | 9.05 | 47.14 | 1.31 | 2.82 | N/A |
| Naive | 7.43 | 9.98 | 53.27 | 1.49 | -1.27 | N/A |

---

## 2. Total Marketplace Demand Benchmark (`ALL_MARKETPLACE`)

| model_name | mae | rmse | wape_pct | mase | bias_pct | picp_90_pct |
| --- | --- | --- | --- | --- | --- | --- |
| ExponentialSmoothing_7d | 70.56 | 101.41 | 28.95 | 1.77 | 5.90 | N/A |
| SeasonalNaive_7d | 73.82 | 102.73 | 30.29 | 1.85 | 0.93 | N/A |
| RandomForest | 75.30 | 101.29 | 30.90 | 1.89 | 3.81 | 8.93 |
| MovingAverage_14d | 86.48 | 108.14 | 35.49 | 2.17 | -2.70 | N/A |
| Naive | 90.05 | 120.10 | 36.95 | 2.26 | -0.90 | N/A |
| XGBoost | 99.19 | 140.52 | 40.70 | 2.49 | 20.64 | 8.04 |

---

## 3. Horizon-Specific Accuracy & Bias Breakdown (Categories)

| model_name | horizon_bucket | mae | rmse | wape_pct | bias_pct |
| --- | --- | --- | --- | --- | --- |
| Naive | 1-7d (Short) | 5.60 | 7.45 | 39.18 | -3.72 |
| Naive | 8-14d (Medium) | 6.52 | 8.59 | 43.03 | -9.13 |
| Naive | 15-28d (Extended) | 8.80 | 11.60 | 66.82 | 4.58 |
| SeasonalNaive_7d | 1-7d (Short) | 5.97 | 8.08 | 41.76 | 0.27 |
| SeasonalNaive_7d | 8-14d (Medium) | 5.53 | 7.42 | 36.51 | -5.36 |
| SeasonalNaive_7d | 15-28d (Extended) | 7.40 | 10.19 | 56.18 | 8.92 |
| MovingAverage_14d | 1-7d (Short) | 5.35 | 7.03 | 37.44 | -4.01 |
| MovingAverage_14d | 8-14d (Medium) | 5.33 | 7.33 | 35.17 | -9.40 |
| MovingAverage_14d | 15-28d (Extended) | 7.12 | 9.36 | 54.05 | 4.27 |
| ExponentialSmoothing_7d | 1-7d (Short) | 4.68 | 6.12 | 32.71 | 1.38 |
| ExponentialSmoothing_7d | 8-14d (Medium) | 4.58 | 6.27 | 30.24 | -4.31 |
| ExponentialSmoothing_7d | 15-28d (Extended) | 6.73 | 9.22 | 51.10 | 10.12 |
| RandomForest | 1-7d (Short) | 4.83 | 6.26 | 33.76 | -3.05 |
| RandomForest | 8-14d (Medium) | 4.63 | 6.32 | 30.56 | -5.59 |
| RandomForest | 15-28d (Extended) | 7.03 | 9.57 | 53.39 | 18.62 |
| XGBoost | 1-7d (Short) | 5.03 | 6.62 | 35.16 | -4.67 |
| XGBoost | 8-14d (Medium) | 4.63 | 6.42 | 30.54 | -9.69 |
| XGBoost | 15-28d (Extended) | 6.73 | 9.06 | 51.10 | 3.29 |

---

## 4. Top 12 Most Important Causal Features (XGBoost)

| feature | importance |
| --- | --- |
| roll_mean_7 | 0.44 |
| series_code | 0.20 |
| lag_1 | 0.17 |
| same_weekday_mean_4w | 0.03 |
| is_black_friday_window | 0.03 |
| roll_max_28 | 0.01 |
| roll_max_7 | 0.01 |
| lag_7 | 0.01 |
| day_of_week | 0.01 |
| is_holiday | 0.01 |
| dow_sin | 0.01 |
| roll_mean_28 | 0.01 |

---

## 5. Next 28-Day Demand Forecast Summary (Origin: `2018-08-31`)

| series_id | predicted_28d_units | avg_daily_units | lower_90_sum | upper_90_sum |
| --- | --- | --- | --- | --- |
| ALL_MARKETPLACE | 2,476.68 | 88.45 | 1,956.30 | 2,889.66 |
| health_beauty | 242.51 | 8.66 | 8.43 | 655.48 |
| housewares | 221.89 | 7.92 | 6.28 | 634.86 |
| bed_bath_table | 214.29 | 7.65 | 5.78 | 627.26 |
| sports_leisure | 210.80 | 7.53 | 4.89 | 623.78 |
| furniture_decor | 192.16 | 6.86 | 3.54 | 605.13 |
| computers_accessories | 184.91 | 6.60 | 3.39 | 597.88 |
| watches_gifts | 173.41 | 6.19 | 1.32 | 586.39 |
| auto | 166.46 | 5.95 | 1.00 | 579.44 |
| telephony | 123.92 | 4.43 | 0.00 | 536.89 |
| toys | 118.85 | 4.24 | 0.00 | 531.82 |
| garden_tools | 112.24 | 4.01 | 0.00 | 525.22 |
| cool_stuff | 103.99 | 3.71 | 0.00 | 516.97 |
