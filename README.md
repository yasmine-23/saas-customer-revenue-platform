# SaaS Customer Intelligence & Revenue Analytics Platform

An end-to-end data engineering project that turns synthetic SaaS subscription events and invoices into monthly revenue metrics. It answers two questions: how much recurring revenue is active at month-end, and which subscription changes explain the difference from the previous month?

## Architecture

```mermaid
flowchart TD
    CSV["Synthetic CSVs"] --> Load["Python ingestion"]
    Load --> Raw["DuckDB raw tables"]
    Raw --> Staging["dbt staging views"]
    Staging --> History["Subscription validity periods"]
    History --> Monthly["Month-end subscription snapshots"]
    Monthly --> MRR["Monthly MRR and movements"]
    Staging --> Invoices["Monthly invoice totals"]
    MRR --> Report["MRR and invoiced amounts"]
    Invoices --> Report
```

**Stack:** Python, DuckDB, dbt Core, Apache Airflow, and GitHub Actions. Airflow runs ingestion before `dbt build` in the CI workflow.

## Business rules

- Closing MRR is the monthly recurring value of subscriptions active at the end of each month.
- Annual plan prices are divided by 12. A EUR 240 annual plan contributes EUR 20 to MRR.
- MRR movements are classified per subscription as new, expansion, contraction, churn, reactivation, or unchanged.
- Invoice totals are grouped by invoice date and reported separately from MRR.
- The demo reports January through June 2026 using synthetic EUR data.

See [MRR rules and reference scenario](docs/mrr-rules.md) for the calculation example.

## Demo results

| Month | Opening MRR | Movement | Closing MRR | Invoiced |
| --- | ---: | --- | ---: | ---: |
| 2026-01 | €0 | New +€30 | €30 | €30 |
| 2026-02 | €30 | Expansion +€20 | €50 | €45 |
| 2026-03 | €50 | Churn −€50 | €0 | €0 |
| 2026-04 | €0 | New +€20 | €20 | €240 |
| 2026-05 | €20 | Reactivation +€50 | €70 | €50 |
| 2026-06 | €70 | Contraction −€20 | €50 | €30 |

The reporting views are `staging.fct_monthly_mrr` for MRR and movement totals, and `staging.fct_monthly_revenue` for MRR alongside invoiced amounts.

## Run locally

From the repository root, create a Python environment. The commands below use Python 3.12 and Git Bash on Windows.

```bash
python -m venv .venv
source .venv/Scripts/activate
```

On Linux or macOS, use `python3 -m venv .venv` and `source .venv/bin/activate`.

```bash
python -m pip install -r requirements.txt
python scripts/load_raw.py
dbt build --profiles-dir .
```

The loader creates `data/saas.duckdb` and loads 2 customers, 3 plans, 6 subscription events, and 6 invoices. Re-running the loader replaces the raw tables.

To inspect the final view:

```bash
python -c "import duckdb; con = duckdb.connect('data/saas.duckdb', read_only=True); print(con.execute('SELECT * FROM staging.fct_monthly_revenue ORDER BY month_end').fetchall())"
```

## Data quality and recovery

- dbt checks required fields, unique identifiers, and relationships between subscription events, customers, and plans.
- SQL tests reconcile monthly MRR movements with closing MRR and compare MRR and invoice totals with hand-calculated reference results.
- The [SaaS pipeline workflow](https://github.com/yasmine-23/saas-customer-revenue-platform/actions/workflows/saas-pipeline.yml) runs the Airflow DAG on a GitHub-hosted Ubuntu runner. It checks the happy path, simulates a missing `invoices.csv`, and reruns the DAG successfully after restoring the file.
