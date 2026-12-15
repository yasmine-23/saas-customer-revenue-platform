"""Load a dataset's CSV files into the DuckDB `raw` schema.

    python scripts/load_raw.py                      # reference dataset (default)
    python scripts/load_raw.py --dataset generated  # needs scripts/generate_data.py first

The dataset can also be chosen with the SAAS_DATASET environment variable, which
dbt reads too, so both steps always use the same one. Re-running replaces the
raw tables.
"""
from __future__ import annotations

import argparse
import os
from datetime import date
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
DATABASE = ROOT / "data" / "saas.duckdb"

DATASETS = {"reference": ROOT / "data" / "reference", "generated": ROOT / "data" / "generated"}

REQUIRED_COLUMNS = {
    "customers": {"customer_id", "customer_name", "country"},
    "plans": {"plan_id", "plan_name", "billing_interval", "price_amount", "currency"},
    "subscription_events": {
        "event_id", "subscription_id", "customer_id", "effective_date", "event_type", "plan_id",
    },
    "invoices": {"invoice_id", "subscription_id", "invoice_date", "amount", "currency"},
}
# Ground truth written by generate_data.py; the reference dataset has none.
OPTIONAL_TABLES = ("expected_monthly_metrics", "expected_cohort_retention")


def read_as_of(directory: Path) -> date:
    path = directory / "as_of_date.txt"
    if not path.is_file():
        raise FileNotFoundError(f"Missing {path}")
    return date.fromisoformat(path.read_text(encoding="utf-8").strip())


def load(dataset: str, database: Path = DATABASE) -> dict[str, int]:
    if dataset not in DATASETS:
        raise SystemExit(f"Unknown dataset {dataset!r}; choose one of {sorted(DATASETS)}")
    directory = DATASETS[dataset]
    as_of = read_as_of(directory)

    # Check every file and header before touching the database.
    for table, required in REQUIRED_COLUMNS.items():
        path = directory / f"{table}.csv"
        if not path.is_file():
            raise FileNotFoundError(f"Missing {path}")
        header = set(path.read_text(encoding="utf-8").splitlines()[0].split(","))
        if missing := required - header:
            raise ValueError(f"{path.name} is missing columns: {sorted(missing)}")

    counts = {}
    database.parent.mkdir(parents=True, exist_ok=True)
    with duckdb.connect(str(database)) as connection:
        connection.execute("BEGIN TRANSACTION")
        connection.execute("CREATE SCHEMA IF NOT EXISTS raw")
        for table in [*REQUIRED_COLUMNS, *OPTIONAL_TABLES]:
            path = directory / f"{table}.csv"
            if not path.is_file():
                connection.execute(f"DROP TABLE IF EXISTS raw.{table}")
                continue
            connection.execute(
                f"""
                CREATE OR REPLACE TABLE raw.{table} AS
                SELECT * FROM read_csv(?, header = true, all_varchar = true)
                """,
                [str(path)],
            )
        connection.execute(
            "CREATE OR REPLACE TABLE raw.dataset_meta AS SELECT ? AS dataset, ? AS as_of_date",
            [dataset, as_of.isoformat()],
        )
        connection.execute("COMMIT")

        for table in [*REQUIRED_COLUMNS, *OPTIONAL_TABLES]:
            exists = connection.execute(
                "SELECT count(*) FROM information_schema.tables "
                "WHERE table_schema = 'raw' AND table_name = ?",
                [table],
            ).fetchone()[0]
            if exists:
                counts[table] = connection.execute(
                    f"SELECT count(*) FROM raw.{table}"
                ).fetchone()[0]
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dataset", default=os.environ.get("SAAS_DATASET", "reference"))
    args = parser.parse_args()
    counts = load(args.dataset)
    print(f"dataset: {args.dataset}")
    for table, count in counts.items():
        print(f"raw.{table}: {count:,} rows")


if __name__ == "__main__":
    main()
