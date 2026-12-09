# Predictive Intelligence & Supply Chain Analytics Platform

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)

An end-to-end AI, time-series demand forecasting, business analytics, and supply chain intelligence platform designed for e-commerce and retail operations.

## Overview

The platform transforms raw operational data into three clearly separated analytical and decision-making layers:

1. **Descriptive Analytics:** SQL and statistical analysis of sales performance, product and category contributions, customer purchasing behavior, RFM segmentation, and cohort retention.
2. **Predictive Intelligence:** Walk-forward validated multi-horizon demand forecasting (comparing statistical baselines, gradient-boosted trees via XGBoost, and attention-based deep learning architectures such as PatchTST) alongside unsupervised anomaly detection.
3. **Explainable Decision Support:** Transparent business-rule calculations for inventory turnover, safety stock, reorder points, stockout/overstock risk scoring, and supplier delivery performance.

## Core Capabilities

- **Sales & Revenue Analytics:** Revenue trends, Average Order Value (AOV), period-over-period growth, regional distribution, and product ranking.
- **Customer Behavior Analytics:** RFM (Recency, Frequency, Monetary) scoring, clustering-based customer segmentation, repeat purchase tracking, and cohort retention analysis.
- **Demand Forecasting:** Daily/weekly/monthly demand prediction with strict chronological validation, leakage prevention, and horizon-specific error evaluation.
- **Inventory & Supply Chain Intelligence:** Days of Inventory Outstanding (DIO), stockout/overstock risk indicators, lead-time variability analysis, and traceable purchase recommendations.
- **Anomaly Detection:** Statistical and machine-learning-based detection of unusual demand shifts, abnormal order patterns, and irregular inventory movements.
- **REST API & Interactive Dashboard:** Versioned FastAPI backend backed by PostgreSQL, paired with a typed React/TypeScript analytical dashboard.

## System Architecture

```text
+-----------------------------------------------------------------------+
|                    Presentation Layer (Frontend)                      |
|               React + TypeScript + Plotly Visualizations              |
+-----------------------------------+-----------------------------------+
                                    | REST API (JSON / OpenAPI)
+-----------------------------------v-----------------------------------+
|                   Application Layer (Backend API)                     |
|         FastAPI -> Routers -> Services -> Repositories / Schemas      |
+-----------------+-------------------------------------+---------------+
                  |                                     |
+-----------------v-----------------+ +-----------------v---------------+
|   Analytics & Decision Engine     | |       ML & Forecasting Core     |
| - Sales & Cohort Analytics (SQL)  | | - Feature Engineering Pipeline  |
| - RFM & Clustering                | | - Baselines, XGBoost, PatchTST  |
| - Inventory & Supplier Rules      | | - Anomaly Detection             |
+-----------------+-----------------+ +--------+----------------+-------+
                  |                            |                |
                  |         +------------------+                |
                  |         |                                   |
+-----------------v---------v-------+           +---------------v-------+
|    Data Storage Layer (RDBMS)     |           |    MLOps & Tracking   |
|  PostgreSQL (Canonical Schema)    |           |  MLflow (Experiments, |
| Keys, Constraints & Indexes      |           |  Metrics & Artifacts) |
+-----------------^-----------------+           +-----------------------+
                  |
+-----------------+-----------------+
|   Data Ingestion & Quality Layer  |
|  Cleaning, Validation & QA Tests  |
+-----------------------------------+
```

## Documentation
Detailed product specifications, business definitions, system architecture, and data contracts are available in the docs/ directory:

- Product Requirements Document

- Business Use Cases & KPI Definitions

- System Architecture & Design Boundaries

- Data Requirements & Canonical Entities

## License
This project is licensed under the MIT License — see the LICENSE file for details.