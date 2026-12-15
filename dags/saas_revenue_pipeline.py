"""SaaS revenue pipeline: (generate data) -> load raw tables -> dbt build.

The dataset comes from the SAAS_DATASET environment variable ("reference" by
default, or "generated"). Each task runs the same command as in the README, in the
project's own virtual environment, so Airflow itself needs neither DuckDB nor dbt.

Airflow runs on Linux and macOS (or WSL on Windows). Without Airflow, run the same
three commands by hand.
"""
import os
import subprocess
from pathlib import Path

from airflow.sdk import dag, task

PROJECT_DIR = Path(__file__).resolve().parents[1]


def project_python() -> str:
    """Python of the project's virtual environment (`SAAS_PYTHON` overrides the search)."""
    override = os.environ.get("SAAS_PYTHON")
    if override:
        return override
    for relative in (".venv/bin/python", ".venv/Scripts/python.exe"):
        candidate = PROJECT_DIR / relative
        if candidate.exists():
            return str(candidate)
    raise RuntimeError(
        "Project virtual environment not found. Create .venv and install requirements.txt, "
        "or set SAAS_PYTHON to a Python that has them."
    )


def project_tool(name: str) -> str:
    """Console script (such as dbt) installed next to the project's Python."""
    folder = Path(project_python()).parent
    for candidate in (folder / name, folder / f"{name}.exe"):
        if candidate.exists():
            return str(candidate)
    raise RuntimeError(f"{name} not found next to {project_python()}; install requirements.txt.")


def dataset() -> str:
    return os.environ.get("SAAS_DATASET", "reference")


def run(*command: str) -> None:
    subprocess.run(command, cwd=PROJECT_DIR, check=True)


@dag(schedule=None, catchup=False, max_active_runs=1)
def saas_revenue_pipeline():
    @task
    def generate_data():
        if dataset() == "generated":
            run(project_python(), "scripts/generate_data.py")
        else:
            print(f"Dataset {dataset()!r} is committed to the repository: nothing to generate.")

    @task
    def load_raw():
        run(project_python(), "scripts/load_raw.py", "--dataset", dataset())

    @task
    def build_dbt():
        run(project_tool("dbt"), "build", "--profiles-dir", ".")

    generate_data() >> load_raw() >> build_dbt()


pipeline = saas_revenue_pipeline()

if __name__ == "__main__":
    run_result = pipeline.test()
    if run_result.state != "success":
        raise SystemExit(1)
