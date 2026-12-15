"""Build the DuckDB database the dashboard reads, if it is missing or incomplete.

    python app/build_database.py

Runs the same three steps as the README on the generated dataset (5,000 customers,
seed 42): generate the CSV files, load them, then `dbt build`, tests included. A hosted
copy of the dashboard (Streamlit Community Cloud) starts without the database, which is
not committed, so the app calls this on its first run.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
DATABASE = ROOT / "data" / "saas.duckdb"
# The marts the dashboard reads: all must exist for the database to count as built.
REQUIRED_TABLES = (
    "fct_monthly_mrr",
    "fct_monthly_revenue",
    "fct_monthly_customer_retention",
    "fct_monthly_mrr_by_country",
    "fct_customer_cohort_retention",
)


def is_complete(database: Path = DATABASE) -> bool:
    if not database.is_file():
        return False
    try:
        with duckdb.connect(str(database), read_only=True) as connection:
            tables = {
                row[0]
                for row in connection.execute(
                    "select table_name from information_schema.tables "
                    "where table_schema = 'marts'"
                ).fetchall()
            }
    except duckdb.Error:
        return False
    return set(REQUIRED_TABLES) <= tables


def dbt_executable() -> str:
    folder = Path(sys.executable).parent
    for candidate in (folder / "dbt", folder / "dbt.exe"):
        if candidate.exists():
            return str(candidate)
    raise RuntimeError(f"dbt not found next to {sys.executable}; install requirements.txt.")


def build(customers: int = 5000, seed: int = 42) -> None:
    """Rebuild the database from scratch; raises CalledProcessError if a step fails.

    The database is deleted when any step fails, dbt tests included.
    """
    env = {**os.environ, "SAAS_DATASET": "generated"}
    DATABASE.unlink(missing_ok=True)
    steps = [
        [sys.executable, "scripts/generate_data.py", "--customers", str(customers),
         "--seed", str(seed)],
        [sys.executable, "scripts/load_raw.py", "--dataset", "generated"],
        [dbt_executable(), "build", "--profiles-dir", ".", "--project-dir", "."],
    ]
    try:
        for command in steps:
            subprocess.run(command, cwd=ROOT, env=env, check=True)
    except Exception:
        # A failed dbt test can leave complete-looking marts behind: never serve them.
        DATABASE.unlink(missing_ok=True)
        raise


if __name__ == "__main__":
    if is_complete():
        print(f"{DATABASE} is already built.")
    else:
        build()
