# System Documentation

This directory serves as the **Single Source of Truth** for business definitions, system architecture, data contracts, dataset governance, ML evaluation, and operational workflows.

## Contents

1. **`01_prd.md` — Product Requirements Document:** Business problem, target personas, functional and non-functional requirements, and measurable success criteria.
2. **`02_business_use_cases.md` — Business Use Cases & KPI Definitions:** Core analytical questions, canonical mathematical formulas, and recommendation explainability contracts.
3. **`03_initial_architecture.md` — System Architecture:** Component boundaries, separation of concerns, technology choices, and data flow across all platform layers.
4. **`04_data_requirements.md` — Data Requirements & Entities:** Required canonical entities, schema expectations, data quality constraints, and synthetic data governance.
5. **`05_dataset_selection_report.md` — Dataset Research & Selection Report:** Comparative evaluation of public retail datasets, selection rationale for Olist, and documented entity gaps.
6. **`06_data_dictionary.md` — Data Dictionary:** Column-level definitions, types, constraints, and source mappings for the canonical schema.
7. **`07_er_diagram.md` — Entity-Relationship Diagram:** Normalized relational schema blueprint with primary keys, foreign keys, and indexes.
8. **`08_data_quality_report.md` — Data Quality Report:** Programmatic audit of raw dataset completeness, duplicates, temporal ranges, anomalies, and key integrity.
9. **`09_eda_business_analytics_report.md` — EDA & Business Analytics Report:** SQL-backed sales KPIs, trends, seasonality, Pareto category/product rankings, regional metrics, fulfillment reliability, and demand sparsity baseline.
10. **`10_customer_analytics_report.md` — Customer Analytics Report:** Observed RFM segmentation, unsupervised clustering benchmarks, monthly cohort retention matrix, at-risk repeat buyers, and CLV feasibility evaluation.
11. **`11_demand_forecasting_baseline_report.md` — Demand Forecasting Foundation Report:** Walk-forward validation comparing Naive, Seasonal Naive, Moving Average, Exponential Smoothing, Random Forest, and XGBoost across multi-horizon windows.
12. **`12_attention_forecasting_report.md` — Attention-Based Deep Learning Forecasting Report:** Mathematical foundations of PatchTST, TensorFlow/Keras implementation, RevIN scale normalization, compute profiling, and head-to-head comparison against XGBoost and statistical baselines.
13. **`13_inventory_supply_chain_report.md` — Inventory & Supply Chain Intelligence Report:** Real observed supplier delivery reliability and lead-time variability integrated with demand forecasts and isolated synthetic stock simulation for explainable purchasing recommendations.
14. **`14_anomaly_detection_report.md` — Anomaly Detection & False-Positive Report:** Statistical demand shift detection, multivariate Isolation Forest order monitoring, robust inventory movement alerts, and threshold sensitivity analysis.
15. **`15_mlops_and_operations.md` — MLOps, Containerization & Operations Guide:** MLflow tracking, monitoring thresholds (data quality, PSI drift, forecast degradation, latency), Docker Compose stack, and GitHub Actions CI.
16. **`16_design_decisions_and_interview_guide.md` — Design Decisions & Technical Interview Guide:** Engineering rationale, ML trade-offs, data governance guardrails, and interview Q&A preparation.
17. **`17_demo_scenarios_and_verification.md` — Demo Scenarios & Verification Checklist:** Step-by-step API smoke checks, 8-page dashboard walkthrough, MLflow UI demo, and end-to-end verification commands.
18. **`18_technical_presentation_outline.md` — Technical Presentation Outline:** 10-slide presentation deck blueprint with verified metrics, visual cues, and a 5-minute live demo flow for interviews and portfolio reviews.