import shutil

import duckdb
import generate_data as gd
import load_raw
import pytest


@pytest.fixture
def reference_copy(tmp_path, monkeypatch):
    directory = tmp_path / "reference"
    shutil.copytree(load_raw.ROOT / "data" / "reference", directory)
    monkeypatch.setitem(load_raw.DATASETS, "reference", directory)
    return directory


def test_reference_dataset_loads_with_expected_counts(tmp_path):
    counts = load_raw.load("reference", tmp_path / "t.duckdb")
    assert counts == {"customers": 2, "plans": 3, "subscription_events": 6, "invoices": 6}


def test_dataset_meta_records_the_as_of_date(tmp_path):
    load_raw.load("reference", tmp_path / "t.duckdb")
    with duckdb.connect(str(tmp_path / "t.duckdb"), read_only=True) as con:
        assert con.execute("select dataset, as_of_date from raw.dataset_meta").fetchone() == (
            "reference",
            "2026-06-30",
        )


def test_missing_file_is_reported_by_name_and_database_is_untouched(tmp_path, reference_copy):
    (reference_copy / "invoices.csv").unlink()
    database = tmp_path / "t.duckdb"
    with pytest.raises(FileNotFoundError, match="invoices.csv"):
        load_raw.load("reference", database)
    assert not database.exists()


def test_missing_column_is_rejected(tmp_path, reference_copy):
    (reference_copy / "plans.csv").write_text("plan_id,plan_name\nbasic,Basic\n", encoding="utf-8")
    with pytest.raises(ValueError, match="plans.csv is missing columns"):
        load_raw.load("reference", tmp_path / "t.duckdb")


def test_unknown_dataset_is_rejected(tmp_path):
    with pytest.raises(SystemExit):
        load_raw.load("nope", tmp_path / "t.duckdb")


def test_ground_truth_table_is_dropped_when_switching_back_to_reference(tmp_path, monkeypatch):
    generated = tmp_path / "generated"
    gd.write_dataset(generated, customers=50, seed=1)
    monkeypatch.setitem(load_raw.DATASETS, "generated", generated)
    database = tmp_path / "t.duckdb"
    ground_truth = {"expected_monthly_metrics", "expected_cohort_retention"}
    assert ground_truth <= set(load_raw.load("generated", database))
    assert not ground_truth & set(load_raw.load("reference", database))
    with duckdb.connect(str(database), read_only=True) as con:
        rows = con.execute("select table_name from information_schema.tables").fetchall()
    tables = {r[0] for r in rows}
    assert not ground_truth & tables
