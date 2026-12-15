"""Streamlit dashboard on the dbt marts.

    streamlit run app/dashboard.py

Reads `data/saas.duckdb` (or the file named by SAAS_DUCKDB) in read-only mode. If the
default database is missing, the first run builds it on the generated dataset (see
`app/build_database.py`), which is how the hosted copy starts. It only reads the `marts`
tables: every figure shown here is one the dbt tests have already checked.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import altair as alt
import duckdb
import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_database  # noqa: E402  (sibling module, found through the line above)

ROOT = Path(__file__).resolve().parents[1]
# SAAS_DUCKDB points the dashboard at another file (the tests use it); that file is
# never built automatically.
CUSTOM_DATABASE = os.environ.get("SAAS_DUCKDB")
DATABASE = Path(CUSTOM_DATABASE) if CUSTOM_DATABASE else build_database.DATABASE

# Fixed order: a movement keeps its color whatever the month or filter.
MOVEMENTS = {
    "new_mrr_eur": ("New", "#257de0"),
    "expansion_mrr_eur": ("Expansion", "#f47230"),
    "reactivation_mrr_eur": ("Reactivation", "#00b894"),
    "contraction_mrr_eur": ("Contraction", "#f2a600"),
    "churn_mrr_eur": ("Churn", "#ee7fac"),
}
SERIES = "#257de0"
SECOND = "#f47230"
SEQUENTIAL = ["#cce3fd", "#84b9f3", "#338ced", "#1b64be", "#0e3d7e"]


@st.cache_data(show_spinner=False)
def query(sql: str) -> pd.DataFrame:
    with duckdb.connect(str(DATABASE), read_only=True) as connection:
        return connection.execute(sql).df()


def load() -> dict[str, pd.DataFrame]:
    return {
        "meta": query(
            "select dataset, cast(as_of_date as date) as as_of_date from raw.dataset_meta"
        ),
        "mrr": query(
            "select month_end, "
            + ", ".join(f"cast({c} as double) as {c}" for c in [
                "opening_mrr_eur", *MOVEMENTS, "net_mrr_change_eur", "closing_mrr_eur",
            ])
            + " from marts.fct_monthly_mrr order by month_end"
        ),
        "revenue": query(
            "select month_end, cast(invoiced_amount_eur as double) as invoiced_amount_eur "
            "from marts.fct_monthly_revenue order by month_end"
        ),
        "retention": query(
            "select month_end, active_customers, opening_active_customers, churned_customers, "
            "cast(net_revenue_retention as double) as nrr, "
            "cast(gross_revenue_retention as double) as grr, "
            "cast(logo_churn_rate as double) as logo_churn "
            "from marts.fct_monthly_customer_retention order by month_end"
        ),
        "country": query(
            "select month_end, country, cast(closing_mrr_eur as double) as closing_mrr_eur, "
            "active_customers, cast(arpa_eur as double) as arpa_eur "
            "from marts.fct_monthly_mrr_by_country"
        ),
        "cohort": query(
            "select cohort_month, months_since_start, cohort_customers, retained_customers, "
            "cast(logo_retention_rate as double) as logo_retention, "
            "cast(revenue_retention_rate as double) as revenue_retention "
            "from marts.fct_customer_cohort_retention"
        ),
    }


def eur(value: float) -> str:
    return f"€{value:,.0f}"


def pct(value: float | None) -> str:
    return "–" if value is None or pd.isna(value) else f"{value:.1%}"


def delta(current: float | None, previous: float | None, points: bool = False) -> str | None:
    if previous is None or current is None or pd.isna(previous) or pd.isna(current):
        return None
    if points:
        return f"{(current - previous) * 100:+.1f} pts"
    return f"{current - previous:+,.0f}"


def kpis(data: dict[str, pd.DataFrame], month: pd.Timestamp) -> None:
    mrr = data["mrr"].set_index("month_end")
    retention = data["retention"].set_index("month_end")
    previous = mrr.index[mrr.index < month].max() if (mrr.index < month).any() else None

    def value(frame, column, at):
        return None if at is None else frame.at[at, column]

    columns = st.columns(5)
    columns[0].metric(
        "Closing MRR",
        eur(value(mrr, "closing_mrr_eur", month)),
        delta(value(mrr, "closing_mrr_eur", month), value(mrr, "closing_mrr_eur", previous)),
        help="Monthly recurring value of subscriptions active at month-end.",
    )
    columns[1].metric(
        "Active customers",
        f"{value(retention, 'active_customers', month):,}",
        delta(
            value(retention, "active_customers", month),
            value(retention, "active_customers", previous),
        ),
    )
    columns[2].metric(
        "Net revenue retention",
        pct(value(retention, "nrr", month)),
        delta(value(retention, "nrr", month), value(retention, "nrr", previous), points=True),
        help="Closing MRR of the customers active at month start / their opening MRR.",
    )
    columns[3].metric(
        "Gross revenue retention",
        pct(value(retention, "grr", month)),
        delta(value(retention, "grr", month), value(retention, "grr", previous), points=True),
        help="Same as NRR, each customer capped at its opening MRR.",
    )
    columns[4].metric(
        "Logo churn",
        pct(value(retention, "logo_churn", month)),
        delta(
            value(retention, "logo_churn", month),
            value(retention, "logo_churn", previous),
            points=True,
        ),
        delta_color="inverse",
        help="Customers active at month start with no MRR left at month-end.",
    )


def month_rule(month: pd.Timestamp) -> alt.Chart:
    return (
        alt.Chart(pd.DataFrame({"month_end": [month]}))
        .mark_rule(strokeDash=[4, 4], color="#666666")
        .encode(x="yearmonth(month_end):T")
    )


def mrr_tab(data: dict[str, pd.DataFrame], month: pd.Timestamp) -> None:
    mrr = data["mrr"]
    closing = (
        alt.Chart(mrr)
        .mark_line(color=SERIES, strokeWidth=2, point=alt.OverlayMarkDef(size=30, filled=True))
        .encode(
            x=alt.X("yearmonth(month_end):T", title=None, axis=alt.Axis(format="%b %y")),
            y=alt.Y("closing_mrr_eur:Q", title="Closing MRR (EUR)"),
            tooltip=[
                alt.Tooltip("month_end:T", title="Month", format="%b %Y"),
                alt.Tooltip("closing_mrr_eur:Q", title="Closing MRR", format=",.0f"),
            ],
        )
    )
    st.subheader("Closing MRR")
    st.altair_chart((closing + month_rule(month)).properties(height=280), width="stretch")

    movements = mrr.melt(
        id_vars="month_end", value_vars=list(MOVEMENTS), var_name="column", value_name="eur"
    )
    movements["movement"] = movements["column"].map(lambda c: MOVEMENTS[c][0])
    bars = (
        alt.Chart(movements)
        .mark_bar(width={"band": 0.7})
        .encode(
            x=alt.X("yearmonth(month_end):O", title=None, axis=alt.Axis(format="%b %y")),
            y=alt.Y("sum(eur):Q", title="MRR movement (EUR)"),
            color=alt.Color(
                "movement:N",
                scale=alt.Scale(
                    domain=[name for name, _ in MOVEMENTS.values()],
                    range=[color for _, color in MOVEMENTS.values()],
                ),
                legend=alt.Legend(orient="top", title=None),
            ),
            order=alt.Order("movement_order:Q"),
            tooltip=[
                alt.Tooltip("yearmonth(month_end):O", title="Month", format="%b %Y"),
                alt.Tooltip("movement:N", title="Movement"),
                alt.Tooltip("sum(eur):Q", title="EUR", format="+,.0f"),
            ],
        )
        .transform_calculate(
            movement_order="indexof(['New','Expansion','Reactivation','Contraction','Churn'],"
            " datum.movement)"
        )
    )
    st.subheader("What moved MRR each month")
    st.caption("Gains above zero, losses below. Hover a bar for the amount.")
    st.altair_chart(bars.properties(height=300), width="stretch")

    invoiced = data["revenue"].merge(mrr[["month_end", "closing_mrr_eur"]], on="month_end")
    st.subheader("MRR and invoiced amounts")
    st.caption(
        "Annual plans are invoiced up front, so invoices jump when they renew while MRR "
        "spreads them over twelve months."
    )
    long = invoiced.melt(id_vars="month_end", var_name="measure", value_name="eur")
    long["measure"] = long["measure"].map(
        {"closing_mrr_eur": "Closing MRR", "invoiced_amount_eur": "Invoiced"}
    )
    lines = (
        alt.Chart(long)
        .mark_line(strokeWidth=2)
        .encode(
            x=alt.X("yearmonth(month_end):T", title=None, axis=alt.Axis(format="%b %y")),
            y=alt.Y("eur:Q", title="EUR"),
            color=alt.Color(
                "measure:N",
                scale=alt.Scale(domain=["Closing MRR", "Invoiced"], range=[SERIES, SECOND]),
                legend=alt.Legend(orient="top", title=None),
            ),
            tooltip=[
                alt.Tooltip("month_end:T", title="Month", format="%b %Y"),
                alt.Tooltip("measure:N", title="Measure"),
                alt.Tooltip("eur:Q", title="EUR", format=",.0f"),
            ],
        )
    )
    st.altair_chart(lines.properties(height=260), width="stretch")


def retention_tab(data: dict[str, pd.DataFrame], month: pd.Timestamp) -> None:
    retention = data["retention"].dropna(subset=["nrr"])
    if retention.empty:
        st.info("No month has customers with MRR at its start yet.")
        return
    long = retention.melt(id_vars="month_end", value_vars=["nrr", "grr"], var_name="metric")
    long["metric"] = long["metric"].map({"nrr": "Net (NRR)", "grr": "Gross (GRR)"})
    rates = (
        alt.Chart(long)
        .mark_line(strokeWidth=2, point=alt.OverlayMarkDef(size=30, filled=True))
        .encode(
            x=alt.X("yearmonth(month_end):T", title=None, axis=alt.Axis(format="%b %y")),
            y=alt.Y("value:Q", title="Revenue retention", axis=alt.Axis(format="%"),
                    scale=alt.Scale(zero=False)),
            color=alt.Color(
                "metric:N",
                scale=alt.Scale(domain=["Net (NRR)", "Gross (GRR)"], range=[SERIES, SECOND]),
                legend=alt.Legend(orient="top", title=None),
            ),
            tooltip=[
                alt.Tooltip("month_end:T", title="Month", format="%b %Y"),
                alt.Tooltip("metric:N", title="Metric"),
                alt.Tooltip("value:Q", title="Rate", format=".2%"),
            ],
        )
    )
    st.subheader("Monthly revenue retention")
    st.caption("Customers with MRR at the start of the month. NRR above GRR means upgrades.")
    st.altair_chart((rates + month_rule(month)).properties(height=280), width="stretch")

    churn = (
        alt.Chart(retention)
        .mark_bar(color=SERIES, width={"band": 0.7}, cornerRadiusTopLeft=2,
                  cornerRadiusTopRight=2)
        .encode(
            x=alt.X("yearmonth(month_end):O", title=None, axis=alt.Axis(format="%b %y")),
            y=alt.Y("logo_churn:Q", title="Logo churn", axis=alt.Axis(format="%")),
            tooltip=[
                alt.Tooltip("yearmonth(month_end):O", title="Month", format="%b %Y"),
                alt.Tooltip("logo_churn:Q", title="Logo churn", format=".2%"),
                alt.Tooltip("churned_customers:Q", title="Churned customers"),
                alt.Tooltip("opening_active_customers:Q", title="Customers at month start"),
            ],
        )
    )
    st.subheader("Logo churn")
    st.altair_chart(churn.properties(height=240), width="stretch")


def cohort_tab(data: dict[str, pd.DataFrame]) -> None:
    cohort = data["cohort"]
    measure = st.radio(
        "Measure", ["Logo retention", "Revenue retention"], horizontal=True,
        help="Logo: share of the cohort's customers still paying. Revenue: cohort MRR "
        "compared with its first month (can exceed 100% with upgrades).",
    )
    column = "logo_retention" if measure == "Logo retention" else "revenue_retention"
    min_size = st.slider(
        "Hide cohorts smaller than", 0, int(cohort["cohort_customers"].max()), 0, step=5,
        help="Small cohorts swing a lot from one customer.",
    )
    shown = cohort[cohort["cohort_customers"] >= min_size]
    if shown.empty:
        st.info("No cohort is that large.")
        return
    heatmap = (
        alt.Chart(shown)
        .mark_rect(cornerRadius=2)
        .encode(
            x=alt.X("months_since_start:O", title="Months since first payment",
                    scale=alt.Scale(paddingInner=0.1)),
            y=alt.Y("yearmonth(cohort_month):O", title="Cohort",
                    axis=alt.Axis(format="%b %Y"), scale=alt.Scale(paddingInner=0.1)),
            color=alt.Color(
                f"{column}:Q",
                title=measure,
                scale=alt.Scale(range=SEQUENTIAL, domain=[0.6, 1.0], clamp=True),
                legend=alt.Legend(format="%", orient="top"),
            ),
            tooltip=[
                alt.Tooltip("yearmonth(cohort_month):O", title="Cohort", format="%b %Y"),
                alt.Tooltip("months_since_start:O", title="Months since start"),
                alt.Tooltip("cohort_customers:Q", title="Cohort size"),
                alt.Tooltip("retained_customers:Q", title="Still paying"),
                alt.Tooltip(f"{column}:Q", title=measure, format=".1%"),
            ],
        )
    )
    st.subheader(f"{measure} by signup cohort")
    st.caption("Colors stop at 60%: anything below shares the lightest shade.")
    st.altair_chart(heatmap.properties(height=max(200, 24 * shown["cohort_month"].nunique())),
                    width="stretch")

    curve = (
        shown.assign(weighted=shown[column] * shown["cohort_customers"])
        .groupby("months_since_start", as_index=False)[["weighted", "cohort_customers"]]
        .sum()
    )
    curve[column] = curve["weighted"] / curve["cohort_customers"]
    st.subheader("Average retention curve")
    st.caption(
        "All shown cohorts, weighted by their size. The last points rest on the oldest "
        "cohorts only, which are the smallest: raise the size filter to steady them."
    )
    line = (
        alt.Chart(curve)
        .mark_line(color=SERIES, strokeWidth=2, point=alt.OverlayMarkDef(size=30, filled=True))
        .encode(
            x=alt.X("months_since_start:Q", title="Months since first payment"),
            y=alt.Y(f"{column}:Q", title=measure, axis=alt.Axis(format="%"),
                    scale=alt.Scale(zero=False)),
            tooltip=[
                alt.Tooltip("months_since_start:Q", title="Months since start"),
                alt.Tooltip(f"{column}:Q", title=measure, format=".1%"),
                alt.Tooltip("cohort_customers:Q", title="Customers in the average"),
            ],
        )
    )
    st.altair_chart(line.properties(height=260), width="stretch")


def country_tab(data: dict[str, pd.DataFrame], month: pd.Timestamp) -> None:
    country = data["country"][data["country"]["month_end"] == month].sort_values(
        "closing_mrr_eur", ascending=False
    )
    total = country["closing_mrr_eur"].sum()
    st.subheader(f"MRR by country, {month:%B %Y}")
    bars = (
        alt.Chart(country)
        .mark_bar(color=SERIES, cornerRadiusTopRight=2, cornerRadiusBottomRight=2)
        .encode(
            x=alt.X("closing_mrr_eur:Q", title="Closing MRR (EUR)"),
            y=alt.Y("country:N", sort="-x", title=None),
            tooltip=[
                alt.Tooltip("country:N", title="Country"),
                alt.Tooltip("closing_mrr_eur:Q", title="Closing MRR", format=",.0f"),
                alt.Tooltip("active_customers:Q", title="Active customers"),
                alt.Tooltip("arpa_eur:Q", title="ARPA", format=",.2f"),
            ],
        )
    )
    st.altair_chart(bars.properties(height=34 * max(len(country), 3)), width="stretch")
    table = country.assign(share=country["closing_mrr_eur"] / total if total else 0)
    st.dataframe(
        table[["country", "closing_mrr_eur", "share", "active_customers", "arpa_eur"]],
        hide_index=True,
        width="stretch",
        column_config={
            "country": "Country",
            "closing_mrr_eur": st.column_config.NumberColumn("Closing MRR", format="€%,.0f"),
            "share": st.column_config.NumberColumn("Share of MRR", format="percent"),
            "active_customers": st.column_config.NumberColumn("Active customers"),
            "arpa_eur": st.column_config.NumberColumn("ARPA", format="€%,.2f"),
        },
    )


@st.cache_resource(show_spinner=False)
def ensure_database() -> None:
    """Build the default database once per server process (all visitors wait on it)."""
    if build_database.is_complete():
        return
    with st.spinner(
        "First start: generating 5,000 customers and running dbt with its tests "
        "(about a minute)..."
    ):
        try:
            build_database.build()
        except (subprocess.CalledProcessError, RuntimeError) as error:
            st.error(f"Building the database failed: {error}")
            st.stop()
    query.clear()


def main() -> None:
    st.set_page_config(page_title="SaaS revenue", page_icon="📈", layout="wide")
    if not CUSTOM_DATABASE and not build_database.is_complete():
        ensure_database()
    if not DATABASE.is_file():
        st.error(
            f"No database at `{DATABASE}`. Build it first:\n\n"
            "```\npython scripts/load_raw.py\ndbt build --profiles-dir .\n```"
        )
        st.stop()
    data = load()
    meta = data["meta"].iloc[0]
    months = list(data["mrr"]["month_end"])

    with st.sidebar:
        st.header("Filters")
        month = st.selectbox(
            "Month", months[::-1], format_func=lambda m: f"{m:%B %Y}",
            help="Month used for the headline figures and the country split.",
        )
        st.divider()
        st.caption(f"Dataset: **{meta['dataset']}**, data up to {meta['as_of_date']:%d %B %Y}.")
        st.caption(
            "Figures come from the dbt `marts` tables, checked by the project's tests "
            "against hand-calculated and independently computed results."
        )

    st.title("SaaS revenue and retention")
    st.caption(f"Month-end figures for {month:%B %Y}, compared with the previous month.")
    kpis(data, month)

    tabs = st.tabs(["MRR", "Retention", "Cohorts", "Countries"])
    with tabs[0]:
        mrr_tab(data, month)
    with tabs[1]:
        retention_tab(data, month)
    with tabs[2]:
        cohort_tab(data)
    with tabs[3]:
        country_tab(data, month)


main()
