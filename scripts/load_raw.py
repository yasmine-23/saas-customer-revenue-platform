from pathlib import Path

import duckdb


ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
DATABASE = ROOT / "data" / "saas.duckdb"

TABLES = ("customers", "plans", "subscription_events", "invoices")


def main():
    with duckdb.connect(str(DATABASE)) as connection:
        connection.execute("BEGIN TRANSACTION")
        connection.execute("CREATE SCHEMA IF NOT EXISTS raw")

        for table in TABLES:
            csv_path = RAW_DIR / f"{table}.csv"
            connection.execute(
                f"""
                CREATE OR REPLACE TABLE raw.{table} AS
                SELECT *
                FROM read_csv(?, header = true, all_varchar = true)
                """,
                [str(csv_path)],
            )

        connection.execute("COMMIT")

        for table in TABLES:
            row_count = connection.execute(
                f"SELECT count(*) FROM raw.{table}"
            ).fetchone()[0]
            print(f"raw.{table}: {row_count} rows")


if __name__ == "__main__":
    main()
