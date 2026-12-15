"""Run the Streamlit dashboard headlessly on a tiny marts database."""
from pathlib import Path

import duckdb
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parents[1] / "app" / "dashboard.py")

MARTS = """
create schema raw;
create schema marts;
create table raw.dataset_meta as select 'reference' as dataset, '2026-03-31' as as_of_date;
create table marts.fct_monthly_mrr as select * from (values
    (date '2026-01-31',  0.0, 100.0, 0.0, 0.0,   0.0,   0.0, 100.0, 100.0),
    (date '2026-02-28', 100.0, 50.0, 20.0, 0.0, 0.0, -30.0,  40.0, 140.0),
    (date '2026-03-31', 140.0,  0.0, 0.0, 0.0, -10.0, 0.0, -10.0, 130.0)
) t(month_end, opening_mrr_eur, new_mrr_eur, expansion_mrr_eur, reactivation_mrr_eur,
    contraction_mrr_eur, churn_mrr_eur, net_mrr_change_eur, closing_mrr_eur);
create table marts.fct_monthly_revenue as select * from (values
    (date '2026-01-31', 100.0, 100.0), (date '2026-02-28', 140.0, 600.0),
    (date '2026-03-31', 130.0, 90.0)
) t(month_end, closing_mrr_eur, invoiced_amount_eur);
create table marts.fct_monthly_customer_retention as select * from (values
    (date '2026-01-31', 2, 0, 0, null, null, null),
    (date '2026-02-28', 3, 2, 1, 0.9, 0.7, 0.5),
    (date '2026-03-31', 3, 3, 0, 0.9286, 0.9286, 0.0)
) t(month_end, active_customers, opening_active_customers, churned_customers,
    net_revenue_retention, gross_revenue_retention, logo_churn_rate);
create table marts.fct_monthly_mrr_by_country as select * from (values
    (date '2026-03-31', 'FR', 80.0, 2, 40.0), (date '2026-03-31', 'DE', 50.0, 1, 50.0)
) t(month_end, country, closing_mrr_eur, active_customers, arpa_eur);
create table marts.fct_customer_cohort_retention as select * from (values
    (date '2026-01-31', 0, 2, 2, 1.0, 1.0), (date '2026-01-31', 1, 2, 1, 0.5, 0.9),
    (date '2026-01-31', 2, 2, 2, 1.0, 0.95), (date '2026-02-28', 0, 1, 1, 1.0, 1.0),
    (date '2026-02-28', 1, 1, 1, 1.0, 1.0)
) t(cohort_month, months_since_start, cohort_customers, retained_customers,
    logo_retention_rate, revenue_retention_rate);
"""


@pytest.fixture
def database(tmp_path, monkeypatch):
    path = tmp_path / "dashboard_fixture.duckdb"
    with duckdb.connect(str(path)) as connection:
        connection.execute(MARTS)
    monkeypatch.setenv("SAAS_DUCKDB", str(path))
    return path


def test_dashboard_shows_latest_month_without_errors(database):
    app = AppTest.from_file(APP, default_timeout=30).run()
    assert not app.exception
    assert app.selectbox[0].value.strftime("%Y-%m") == "2026-03"
    metrics = {m.label: m.value for m in app.metric}
    assert metrics["Closing MRR"] == "€130"
    assert metrics["Active customers"] == "3"
    assert metrics["Logo churn"] == "0.0%"
    assert app.metric[0].delta == "-10"


def test_choosing_another_month_updates_the_figures(database):
    app = AppTest.from_file(APP, default_timeout=30).run()
    app.selectbox[0].set_value(pd.Timestamp("2026-02-28")).run()
    assert not app.exception
    metrics = {m.label: m.value for m in app.metric}
    assert metrics["Closing MRR"] == "€140"
    assert metrics["Net revenue retention"] == "90.0%"
    assert metrics["Logo churn"] == "50.0%"


def test_missing_database_shows_build_instructions(tmp_path, monkeypatch):
    monkeypatch.setenv("SAAS_DUCKDB", str(tmp_path / "missing.duckdb"))
    app = AppTest.from_file(APP, default_timeout=30).run()
    assert not app.exception
    assert "dbt build" in app.error[0].value



def test_hosting_requirements_match_the_project_pins():
    root = Path(APP).parents[1]

    def pins(path):
        lines = (line.strip() for line in path.read_text(encoding="utf-8").splitlines())
        return {line for line in lines if line and not line.startswith(("#", "-r"))}

    project = pins(root / "requirements.txt") | pins(root / "requirements-app.txt")
    assert pins(root / "app" / "requirements.txt") == project
