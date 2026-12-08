import subprocess
from pathlib import Path

from airflow.sdk import dag, task


PROJECT_DIR = Path(__file__).resolve().parents[1]
PROJECT_BIN = PROJECT_DIR / ".venv" / "bin"


@dag(schedule=None, catchup=False, max_active_runs=1)
def saas_revenue_pipeline():
    @task
    def load_raw():
        subprocess.run(
            [str(PROJECT_BIN / "python"), "scripts/load_raw.py"],
            cwd=PROJECT_DIR,
            check=True,
        )

    @task
    def build_dbt():
        subprocess.run(
            [str(PROJECT_BIN / "dbt"), "build", "--profiles-dir", "."],
            cwd=PROJECT_DIR,
            check=True,
        )

    load_raw() >> build_dbt()


pipeline = saas_revenue_pipeline()

if __name__ == "__main__":
    run = pipeline.test()
    if run.state != "success":
        raise SystemExit(1)
