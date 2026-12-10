# Attention-Based Deep Learning Forecasting Report (PatchTST)

Architectural foundations, TensorFlow/Keras implementation details, and chronological walk-forward comparison of **PatchTST** against statistical baselines and tree models.

---

## 1. Mathematical & Architectural Foundations

### Why Attention-Based Patching Over Recurrent Networks (LSTM/GRU)
- **No Sequential Bottleneck:** Recurrent models (LSTM/GRU) compress historical state step-by-step into a fixed hidden vector, causing gradient decay and error accumulation over 28-day horizons.
- **Subseries Patching:** Given a univariate lookback window $\mathbf{x} \in \mathbb{R}^{L}$ ($L = 56$ days), PatchTST segments the series into $N = \lfloor (L - P) / S \rfloor + 1 = 13$ overlapping patches of length $P = 8$ days and stride $S = 4$ days. Each patch preserves local multi-day demand structure (such as weekday-to-weekend transitions) while reducing attention sequence length from $56$ to $13$.
- **Linear Projection & Positional Information:** Each patch $\mathbf{p}_i \in \mathbb{R}^{8}$ is projected into latent dimension $d_{\text{model}} = 64$ via $\mathbf{z}_i = \mathbf{p}_i \mathbf{W}_p + \mathbf{b}_p + \mathbf{e}_{\text{pos}, i}$, where $\mathbf{e}_{\text{pos}, i}$ is a learnable positional embedding preserving temporal order.
- **Scaled Dot-Product Multi-Head Self-Attention:** Across $H_{\text{heads}} = 4$ heads and $2$ Pre-LayerNorm encoder blocks, temporal dependencies between any two patches are computed directly via:
  $$\text{Attention}(Q, K, V) = \text{softmax}\left(\frac{QK^T}{\sqrt{d_k}}\right)V$$
- **Reversible Instance Normalization (RevIN):** Before patching, each input window is normalized by its own window mean $\mu_{\mathbf{x}}$ and standard deviation $\sigma_{\mathbf{x}}$, then denormalized at the output. This eliminates scale mismatch between high-volume marketplace totals (~250 units/day) and individual categories (~5–30 units/day).
- **Direct Multi-Horizon Output Head:** Instead of recursive step-by-step rollout, a linear head maps flattened encoder representations directly to all $H = 28$ future steps in one pass.

### Evaluation of Temporal Fusion Transformer (TFT)
- **Decision:** TFT is **not** introduced for this dataset.
- **Technical Justification:** TFT's architectural advantage relies on rich dynamic observed covariates (daily price changes, active promotions, stockout flags) and static entity metadata across thousands of long series. Because Olist lacks historical promotional/price logs and contains ~608 active days per series, TFT's variable selection networks and gated residual layers add high parameter overhead and overfitting risk without justifying covariates.

---

## 2. Category-Level Multi-Horizon Benchmark (All Models)

| model_name | mae | rmse | wape_pct | mase | bias_pct | picp_90_pct |
| --- | --- | --- | --- | --- | --- | --- |
| PatchTST | 5.32 | 7.19 | 38.16 | 1.06 | 1.53 | 89.43 |
| ExponentialSmoothing_7d | 5.68 | 7.86 | 40.72 | 1.13 | 3.96 | N/A |
| XGBoost | 5.78 | 7.90 | 41.43 | 1.15 | -2.27 | 76.64 |
| RandomForest | 5.88 | 8.10 | 42.16 | 1.18 | 6.48 | 70.39 |
| MovingAverage_14d | 6.23 | 8.34 | 44.66 | 1.23 | -1.56 | N/A |
| SeasonalNaive_7d | 6.58 | 9.05 | 47.14 | 1.31 | 2.82 | N/A |
| Naive | 7.43 | 9.98 | 53.27 | 1.49 | -1.27 | N/A |

---

## 3. Total Marketplace Demand Benchmark (`ALL_MARKETPLACE`)

| model_name | mae | rmse | wape_pct | mase | bias_pct | picp_90_pct |
| --- | --- | --- | --- | --- | --- | --- |
| PatchTST | 60.99 | 81.83 | 25.03 | 1.53 | 0.18 | 15.18 |
| ExponentialSmoothing_7d | 70.56 | 101.41 | 28.95 | 1.77 | 5.90 | N/A |
| SeasonalNaive_7d | 73.82 | 102.73 | 30.29 | 1.85 | 0.93 | N/A |
| RandomForest | 75.30 | 101.29 | 30.90 | 1.89 | 3.81 | 8.93 |
| MovingAverage_14d | 86.48 | 108.14 | 35.49 | 2.17 | -2.70 | N/A |
| Naive | 90.05 | 120.10 | 36.95 | 2.26 | -0.90 | N/A |
| XGBoost | 99.19 | 140.52 | 40.70 | 2.49 | 20.64 | 8.04 |

---

## 4. Horizon-Specific Comparison (Top Model Families)

| model_name | horizon_bucket | mae | rmse | wape_pct | bias_pct |
| --- | --- | --- | --- | --- | --- |
| ExponentialSmoothing_7d | 1-7d (Short) | 4.68 | 6.12 | 32.71 | 1.38 |
| ExponentialSmoothing_7d | 8-14d (Medium) | 4.58 | 6.27 | 30.24 | -4.31 |
| ExponentialSmoothing_7d | 15-28d (Extended) | 6.73 | 9.22 | 51.10 | 10.12 |
| XGBoost | 1-7d (Short) | 5.03 | 6.62 | 35.16 | -4.67 |
| XGBoost | 8-14d (Medium) | 4.63 | 6.42 | 30.54 | -9.69 |
| XGBoost | 15-28d (Extended) | 6.73 | 9.06 | 51.10 | 3.29 |
| PatchTST | 1-7d (Short) | 4.69 | 6.26 | 32.81 | 0.94 |
| PatchTST | 8-14d (Medium) | 4.43 | 5.99 | 29.21 | -5.80 |
| PatchTST | 15-28d (Extended) | 6.09 | 8.12 | 46.22 | 6.07 |

---

## 5. Computational Cost & Inference Latency Profile

| Metric | PatchTST (TensorFlow / Keras) |
| :--- | ---: |
| Trainable Parameters | 91,804 |
| Input Window / Patch Config | `L=56, P=8, S=4` (13 tokens) |
| Average Fold Training Time (CPU) | 31.26 s |
| Total 4-Fold Backtest Time | 125.03 s |
| Full 13-Series Batch Inference Latency | 150.01 ms |

---

## 6. Model Selection Findings & Limitations

- **Category Granularity:** PatchTST achieves **38.16% WAPE** compared to **41.43%** for XGBoost and **40.72%** for Holt-Winters Exponential Smoothing.
- **Aggregate Scale Robustness (`ALL_MARKETPLACE`):** Because RevIN normalizes each series window independently, PatchTST achieves **25.03% WAPE** on total marketplace demand, avoiding the scale-extrapolation bias observed in pooled unscaled XGBoost (**40.70% WAPE**).
- **Limitations:** Pure univariate PatchTST does not ingest known-future holiday flags (e.g., Black Friday spikes), and daily category demand remains inherently noisy due to sparse single-unit e-commerce orders.
