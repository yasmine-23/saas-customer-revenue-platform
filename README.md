# SaaS Customer Intelligence & Revenue Analytics Platform

**Status:** en cours

This project builds an analytics platform for a subscription business by
integrating synthetic CRM, subscription, and billing data. Incremental dbt
models will track customer lifecycle events, while SCD Type 2 will preserve
subscription plan history.

The analytical layer will report monthly recurring revenue (MRR), expansion,
contraction, and churn. Test scenarios will cover upgrades, cancellations,
and reactivations and verify that opening MRR reconciles with closing MRR.

**Stack:** Apache Airflow, dbt Core, DuckDB, GitHub Actions  
**Data:** Synthetic CRM, subscription, and billing events  
**Deliverables:** Orchestrated pipeline, documented dbt models, revenue
reconciliation tests, and CI workflow.
