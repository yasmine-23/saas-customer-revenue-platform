# SaaS Customer Intelligence & Revenue Analytics Platform

An end-to-end data engineering project that turns SaaS subscription events and invoices into monthly revenue and customer metrics. It answers five questions: how much recurring revenue (MRR) is active at month-end, which subscription changes explain the change from the previous month, how much revenue is kept from existing customers (retention), how each signup cohort ages, and where revenue comes from (country).

Every figure is checked twice: against a hand-calculated reference dataset, and against an independent Python calculation on up to 50,000 generated customers.

**Live dashboard:** https://saas-customer-revenue-platform-gyg8zpgrvdsa28o4empzq4.streamlit.app/ (built from the generated dataset on its first start; allow a minute if the app was asleep).

**Stack:** Python, DuckDB, dbt Core, Apache Airflow, Streamlit, pytest, ruff, GitHub Actions.

## Architecture

```mermaid
flowchart TD
    Gen["generate_data.py<br/>seeded synthetic data + ground truth"] --> CSV["CSV files"]
    Ref["Reference dataset<br/>6 hand-checked months"] --> CSV
    CSV --> Load["load_raw.py<br/>file and column checks"]
    Load --> Raw["DuckDB raw schema"]
    Raw --> Staging["staging views"]
    Staging --> Periods["subscription validity periods"]
    Periods --> Monthly["month-end snapshots up to the as-of date"]
    Monthly --> Movements["MRR movements per subscription"]
    Movements --> Mrr["marts: MRR and movements"]
    Movements --> Cust["customer-month MRR"]
    Cust --> Ret["marts: NRR, GRR, logo churn"]
    Cust --> Country["marts: MRR by country"]
    Cust --> Cohort["marts: cohort retention"]
    Mrr --> App["Streamlit dashboard"]
    Ret --> App
    Country --> App
    Cohort --> App
    Staging --> Rev["marts: MRR and invoiced amounts"]
    Mrr --> Rev
```

An Airflow DAG (`generate_data` → `load_raw` → `build_dbt`) runs the three steps in CI. Models are in separate schemas: `staging`, `intermediate`, `marts`.

## Two datasets

| | `reference` (default) | `generated` |
|---|---|---|
| Size | 2 customers, 6 events, 6 invoices | 5,000 customers by default (about 5,400 subscriptions, 9,500 events, 32,000 invoices); 50,000 in CI too |
| Purpose | every figure can be checked by hand | volume, and a check against an independent calculation |
| Source | committed in `data/reference/` | `scripts/generate_data.py --seed 42`, not committed |
| Period | January to June 2026 | January 2025 to November 2026 |

Choose one with the `SAAS_DATASET` environment variable; `load_raw.py` and dbt both read it.

The generator simulates plan changes, cancellations, reactivations and several events in the same month. Simplifications: EUR only, no proration (a plan change is invoiced in full at the new price), and at most one event per subscription per day.

## Business rules

- Closing MRR is the monthly recurring value of subscriptions active at the end of each month. An annual plan counts for one twelfth of its price.
- MRR movements are classified per subscription as new, expansion, contraction, churn, reactivation, or unchanged.
- Invoiced amounts are reported separately from MRR.
- Retention is computed per customer, on customers that had MRR at the start of the month: net revenue retention (NRR), gross revenue retention (GRR) and logo churn rate.
- Cohort retention groups customers by their first month with MRR and follows each cohort month by month (logo and revenue retention).
- The monthly calendar runs up to the as-of date of the dataset, so subscriptions that are still active keep being reported after their last event.

Full definitions and the hand-calculated example: [`docs/mrr-rules.md`](docs/mrr-rules.md).

## Results

**Reference dataset** (`marts.fct_monthly_revenue`):

| Month | Opening MRR | Movement | Closing MRR | Invoiced |
| --- | ---: | --- | ---: | ---: |
| 2026-01 | €0 | New +€30 | €30 | €30 |
| 2026-02 | €30 | Expansion +€20 | €50 | €45 |
| 2026-03 | €50 | Churn −€50 | €0 | €0 |
| 2026-04 | €0 | New +€20 | €20 | €240 |
| 2026-05 | €20 | Reactivation +€50 | €70 | €50 |
| 2026-06 | €70 | Contraction −€20 | €50 | €30 |

**Generated dataset, November 2026** (seed 42): closing MRR of €201,490 from 4,164 active customers, net revenue retention 98.26%, gross revenue retention 95.54%, logo churn 2.37%. France is the largest country with €62,390 of MRR. Across cohorts, 91.8% of customers are still paying 3 months after their first month and 81.6% after 12 months, while revenue retention after 12 months is 90.7%: customers who stay tend to upgrade.

![Closing MRR by month](docs/img/closing_mrr.svg)

![Logo retention by signup cohort](docs/img/cohort_retention.svg)

The charts are plain SVG drawn from the marts by `scripts/plot_results.py` (no plotting library): run it after a build on the generated dataset.

## Reporting tables (`marts`)

| Table | Content |
|---|---|
| `fct_monthly_mrr` | opening, new, expansion, contraction, churn, reactivation and closing MRR |
| `fct_monthly_revenue` | closing MRR next to the amounts invoiced in the month |
| `fct_monthly_customer_retention` | active customers, NRR, GRR, logo churn rate |
| `fct_monthly_mrr_by_country` | closing MRR, active customers and ARPA by country |
| `fct_customer_cohort_retention` | per signup cohort and month: cohort size, retained customers, MRR, logo and revenue retention |

Each table has an enforced dbt **contract** (column names and types) and documented columns in [`models/marts/marts.yml`](models/marts/marts.yml): a change that would break a dashboard stops the build instead.

## Dashboard

[`app/dashboard.py`](app/dashboard.py) is a Streamlit dashboard on the marts. It reads the DuckDB file in read-only mode and runs no calculation of its own beyond weighting the average cohort curve, so every figure it shows is one the dbt tests have checked.

- **Headline figures** for a chosen month: closing MRR, active customers, NRR, GRR and logo churn, each compared with the previous month.
- **MRR**: closing MRR over time, the monthly movements (new, expansion, reactivation, contraction, churn), and MRR next to invoiced amounts.
- **Retention**: monthly NRR and GRR, and logo churn.
- **Cohorts**: a logo or revenue retention heatmap by signup cohort, with a filter for small cohorts, and the average retention curve.
- **Countries**: MRR, share, active customers and ARPA by country for the chosen month.

```bash
streamlit run app/dashboard.py
```

If `data/saas.duckdb` is missing, the first run builds it on the generated dataset (5,000 customers, seed 42) with [`app/build_database.py`](app/build_database.py): generation, load, then `dbt build` with all its tests. If any step or test fails, the database is deleted and the dashboard shows the error instead of unchecked figures.

### Deploy on Streamlit Community Cloud

The database is not committed, so the hosted app builds it on its first start (about a minute) and keeps it until the app restarts.

1. Sign in at [share.streamlit.io](https://share.streamlit.io) with GitHub.
2. Create an app from this repository, branch `main`, main file `app/dashboard.py`.
3. In *Advanced settings*, choose Python 3.12.

Streamlit Cloud installs [`app/requirements.txt`](app/requirements.txt), which repeats the project pins; a test fails if they drift apart.

`python_tests/test_dashboard.py` runs the app headlessly on a small fixture database: it checks the headline figures, the month filter and the message shown when the database is missing.

## Run locally

Create a Python 3.12 environment (Git Bash on Windows shown; on Linux or macOS use `python3 -m venv .venv` and `source .venv/bin/activate`).

```bash
python -m venv .venv
source .venv/Scripts/activate
python -m pip install -r requirements-dev.txt
```

`requirements.txt` holds the pipeline (DuckDB, dbt), `requirements-app.txt` adds Streamlit, and `requirements-dev.txt` adds the test and lint tools.

Reference dataset:

```bash
python scripts/load_raw.py
dbt build --profiles-dir .
```

Generated dataset:

```bash
export SAAS_DATASET=generated
python scripts/generate_data.py --customers 5000 --seed 42
python scripts/load_raw.py
dbt build --profiles-dir .
```

Delete `data/saas.duckdb` first if you ran an earlier version of the project: the models now live in the `staging`, `intermediate` and `marts` schemas.

```bash
python -c "import duckdb; con = duckdb.connect('data/saas.duckdb', read_only=True); print(con.execute('SELECT * FROM marts.fct_monthly_customer_retention ORDER BY month_end').fetchall())"
```

## Data quality

**On the files (`load_raw.py`).** Every file and every required column is checked before the database is touched. A missing file stops the load and names the file.

**On the data (dbt).**

- Column tests: unique and non-null identifiers, accepted event types, billing intervals and currency, relationships between events, customers, plans and invoices.
- `assert_valid_event_sequence`: each subscription must follow started → plan changed → cancelled → reactivated. A typo such as `upgraded` would otherwise count as an active subscription.
- `assert_plan_present_unless_cancelled`: a started, changed or reactivated subscription without a plan would be ignored in MRR without any error.
- Positive amounts, and no event or invoice after the as-of date.
- `assert_monthly_mrr_balances` and `assert_country_mrr_matches_total`: movements add up to closing MRR, and the country split adds up to the total.

**Unit tests (dbt).** Three dbt unit tests check the business rules on a few hand-written rows, without any CSV: the one-twelfth rule for annual plans and the month-end snapshot (cancelled and reactivated in the same month is not churn), the six movement types on one subscription's life, and NRR / GRR / logo churn on four customers (expansion, contraction, churn, new). Run them alone with `dbt test --select test_type:unit`.

**Against an independent calculation.**

- Reference dataset: monthly MRR, invoiced amounts and customer retention are compared with hand-calculated results.
- Generated dataset: `generate_data.py` computes the expected metrics in plain Python, with no code shared with the dbt models. `assert_generated_matches_ground_truth` compares 14 columns for each of the 23 months, and `assert_generated_cohorts_match_ground_truth` compares every cohort-month cell (276 for 5,000 customers).
- Cohorts: `assert_cohort_retention_is_consistent` checks that every paying customer is in exactly one cohort, that the cohort size never changes and that the first month retains everybody.

I checked that these tests detect errors: changing the contraction rule, dividing annual prices by 10 instead of 12, classifying a cancellation as a contraction, counting customers without MRR in a cohort, removing a column type from a mart, a mistyped event type and a missing plan each fail the build.

**Python tests** (`pytest`) cover the generator (same seed gives identical files, valid event lifecycle, consistent expected metrics and cohorts) and the loader (missing file, missing column, switching datasets).

## Orchestration and recovery

The DAG [`dags/saas_revenue_pipeline.py`](dags/saas_revenue_pipeline.py) runs `generate_data`, `load_raw` and `build_dbt` in order, each in the project's own environment. It has no schedule and is run in CI with Airflow's `dag.test()`: it is not deployed on an Airflow server. Airflow runs on Linux and macOS (or WSL on Windows); without it, run the commands above by hand.

The [workflow](.github/workflows/saas-pipeline.yml) has three jobs:

1. Lint (ruff) and Python tests, including the dashboard test.
2. dbt on 5,000 and on 50,000 generated customers (a matrix), including the ground-truth comparisons.
3. The Airflow DAG on the reference dataset, which also removes `invoices.csv`, checks that the DAG fails before dbt starts, restores the file and reruns it successfully.

Rerunning is safe: the loader replaces the raw tables, and dbt rebuilds the models.

## Performance

Measured on a laptop (Windows, 8 logical cores, dbt with one thread), seed 42, wall-clock time of each command:

| Customers | Events | Invoices | Rows in the monthly snapshot | Generate | Load | `dbt build` (64 nodes) |
|---:|---:|---:|---:|---:|---:|---:|
| 5,000 | 9,491 | 31,967 | 51,938 | 2 s | 2 s | 22 s |
| 50,000 | 94,473 | 321,577 | 515,860 | 11 s | 3 s | 21 s |

Ten times more data does not change the `dbt build` time in a measurable way: it is spent on dbt's start-up and on running 64 separate nodes, not on the SQL, which DuckDB runs in a few seconds at this volume.

## Limitations

- The data is synthetic. The pipeline runs on one machine with DuckDB, which is enough for the volumes used here and does not replace a warehouse.
- Each run rebuilds everything: there is no incremental loading. At 50,000 customers a full rebuild takes about 20 seconds, so incremental models would add complexity for no gain here; they would be the next step for millions of events.
- There is no scheduler, alerting or deployed Airflow server.
- EUR only, and no proration of plan changes.
