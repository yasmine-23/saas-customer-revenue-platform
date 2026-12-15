"""Draw the README charts from the marts, as plain SVG (no plotting library needed).

    python scripts/plot_results.py      # after dbt build on the generated dataset

Writes `docs/img/closing_mrr.svg` and `docs/img/cohort_retention.svg`.
"""
from __future__ import annotations

from datetime import date
from html import escape
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
DATABASE = ROOT / "data" / "saas.duckdb"
OUT = ROOT / "docs" / "img"

SURFACE, INK, INK_2, GRID, AXIS = "#ffffff", "#191919", "#666666", "#e7e7e7", "#c2c2c2"
SERIES = "#257de0"
# One hue, light to dark, for retention from low to high.
BLUES = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]
FONT = "font-family='Inter, Segoe UI, Helvetica, Arial, sans-serif'"


def text(x, y, value, size=12, color=INK_2, anchor="start", weight="normal") -> str:
    return (
        f"<text x='{x:.1f}' y='{y:.1f}' {FONT} font-size='{size}' fill='{color}' "
        f"text-anchor='{anchor}' font-weight='{weight}'>{escape(str(value))}</text>"
    )


def svg(width: int, height: int, body: list[str], title: str) -> str:
    return "\n".join(
        [
            f"<svg xmlns='http://www.w3.org/2000/svg' width='{width}' height='{height}' "
            f"viewBox='0 0 {width} {height}' role='img' aria-label='{escape(title)}'>",
            f"<title>{escape(title)}</title>",
            f"<rect width='{width}' height='{height}' fill='{SURFACE}' rx='8'/>",
            *body,
            "</svg>",
        ]
    )


def month_label(d: date) -> str:
    return d.strftime("%b %y")


def closing_mrr_chart(rows: list[tuple[date, float]]) -> str:
    width, height = 760, 320
    left, right, top, bottom = 64, 96, 56, 40
    plot_w, plot_h = width - left - right, height - top - bottom
    peak = max(v for _, v in rows)
    step = 50_000
    y_max = -(-peak // step) * step

    def x(i):
        return left + plot_w * i / (len(rows) - 1)

    def y(v):
        return top + plot_h * (1 - v / y_max)

    body = [
        text(left, 26, "Closing MRR by month", 16, INK, weight="600"),
        text(left, 44, "5,000 generated customers, seed 42 (EUR)", 12),
    ]
    tick = 0
    while tick <= y_max:
        body.append(
            f"<line x1='{left}' x2='{left + plot_w}' y1='{y(tick):.1f}' y2='{y(tick):.1f}' "
            f"stroke='{GRID if tick else AXIS}' stroke-width='1'/>"
        )
        body.append(text(left - 8, y(tick) + 4, f"€{tick // 1000:.0f}k", 11, anchor="end"))
        tick += step
    for i, (month, _) in enumerate(rows):
        if (i % 3 == 0 and len(rows) - 1 - i >= 2) or i == len(rows) - 1:
            body.append(text(x(i), height - bottom + 18, month_label(month), 11, anchor="middle"))
    points = " ".join(f"{x(i):.1f},{y(v):.1f}" for i, (_, v) in enumerate(rows))
    body.append(
        f"<polyline points='{points}' fill='none' stroke='{SERIES}' stroke-width='2' "
        "stroke-linejoin='round' stroke-linecap='round'/>"
    )
    last_x, last_y = x(len(rows) - 1), y(rows[-1][1])
    body.append(
        f"<circle cx='{last_x:.1f}' cy='{last_y:.1f}' r='4' fill='{SERIES}' "
        f"stroke='{SURFACE}' stroke-width='2'/>"
    )
    body.append(text(last_x + 10, last_y + 4, f"€{rows[-1][1]:,.0f}", 12, INK, weight="600"))
    return svg(width, height, body, "Closing MRR by month")


def cohort_chart(
    cells: dict[tuple[date, int], float], cohorts: list[date], sizes: dict[date, int]
) -> str:
    max_age = max(age for _, age in cells)
    cell, gap = 22, 2
    left, top = 112, 96
    width = left + (max_age + 1) * cell + 40
    height = top + len(cohorts) * cell + 92
    body = [
        text(16, 26, "Logo retention by signup cohort", 16, INK, weight="600"),
        text(16, 44, "Share of each cohort's customers still paying, by months since start", 12),
        text(16, top - 8, "Cohort", 11),
        text(left, top - 28, "Months since start →", 11),
    ]
    for age in range(0, max_age + 1, 3):
        body.append(text(left + age * cell + cell / 2, top - 8, age, 10, anchor="middle"))
    for row, cohort in enumerate(cohorts):
        y = top + row * cell
        body.append(text(16, y + cell / 2 + 4, month_label(cohort), 10, INK))
        body.append(text(left - 8, y + cell / 2 + 4, f"n={sizes[cohort]}", 10, anchor="end"))
        for age in range(0, max_age + 1):
            rate = cells.get((cohort, age))
            if rate is None:
                continue
            # 60% and below share the lightest step; each step above covers ~7 points.
            index = min(len(BLUES) - 1, max(0, int((rate - 0.6) / 0.4 * len(BLUES))))
            body.append(
                f"<rect x='{left + age * cell + gap / 2:.1f}' y='{y + gap / 2:.1f}' "
                f"width='{cell - gap}' height='{cell - gap}' rx='2' fill='{BLUES[index]}'>"
                f"<title>{month_label(cohort)} cohort, month {age}: {rate:.1%}</title></rect>"
            )
    legend_y = top + len(cohorts) * cell + 28
    body.append(text(left, legend_y - 6, "Logo retention", 11))
    for i, color in enumerate(BLUES):
        body.append(
            f"<rect x='{left + i * 44}' y='{legend_y}' width='42' height='10' rx='2' "
            f"fill='{color}'/>"
        )
    body.append(text(left, legend_y + 26, "≤ 60%", 10))
    body.append(text(left + len(BLUES) * 44 - 2, legend_y + 26, "100%", 10, anchor="end"))
    return svg(width, height, body, "Logo retention by signup cohort")


def main():
    with duckdb.connect(str(DATABASE), read_only=True) as con:
        dataset = con.execute("select dataset from raw.dataset_meta").fetchone()[0]
        if dataset != "generated":
            raise SystemExit("Build the generated dataset first (SAAS_DATASET=generated).")
        mrr = con.execute(
            "select month_end, closing_mrr_eur from marts.fct_monthly_mrr order by month_end"
        ).fetchall()
        cohort_rows = con.execute(
            "select cohort_month, months_since_start, logo_retention_rate, cohort_customers "
            "from marts.fct_customer_cohort_retention"
        ).fetchall()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "closing_mrr.svg").write_text(
        closing_mrr_chart([(m, float(v)) for m, v in mrr]), encoding="utf-8"
    )
    cells = {(c, age): float(rate) for c, age, rate, _ in cohort_rows}
    sizes = {c: n for c, _, _, n in cohort_rows}
    cohorts = sorted(sizes)
    (OUT / "cohort_retention.svg").write_text(
        cohort_chart(cells, cohorts, sizes), encoding="utf-8"
    )
    print(f"written to {OUT}")


if __name__ == "__main__":
    main()
