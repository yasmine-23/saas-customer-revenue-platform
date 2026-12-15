"""Generate a reproducible synthetic SaaS dataset and its ground truth.

    python scripts/generate_data.py --customers 5000 --seed 42

Writes `data/generated/`: customers, plans, subscription_events, invoices, the
as-of date, and the ground truth (`expected_monthly_metrics.csv`,
`expected_cohort_retention.csv`).

The expected metrics are computed here, in plain Python, from the generated
events. They do not share any code with the dbt models, so a dbt test that
compares both detects a bug in either side.

Simplifications (documented in the README): one event per subscription per day,
no proration (a plan change is invoiced in full at the new price), EUR only.
"""
from __future__ import annotations

import argparse
import csv
import random
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT = ROOT / "data" / "generated"

# plan_id, plan_name, billing_interval, price in EUR (annual prices are multiples of 12)
PLANS = [
    ("basic_monthly", "Basic", "monthly", 30),
    ("pro_monthly", "Pro", "monthly", 50),
    ("team_monthly", "Team", "monthly", 120),
    ("starter_annual", "Starter", "annual", 240),
    ("pro_annual", "Pro Annual", "annual", 480),
    ("team_annual", "Team Annual", "annual", 1200),
]
PLAN_WEIGHTS = [30, 25, 8, 20, 12, 5]
PLAN_BY_ID = {p[0]: p for p in PLANS}

COUNTRIES = ["FR", "DE", "ES", "IT", "BE", "NL", "PT", "IE"]
COUNTRY_WEIGHTS = [30, 22, 14, 12, 8, 8, 4, 2]

FIRST_START = date(2025, 1, 1)
AS_OF = date(2026, 11, 30)
LAST_START = date(2026, 11, 28)

P_CANCEL = 0.03
P_CHANGE = 0.05
P_REACTIVATE = 0.06
P_SECOND_EVENT = 0.15
P_SECOND_SUBSCRIPTION = 0.12


def monthly_mrr(plan_id: str) -> int:
    _, _, interval, price = PLAN_BY_ID[plan_id]
    return price if interval == "monthly" else price // 12


def month_end(d: date) -> date:
    first_next = date(d.year + (d.month == 12), d.month % 12 + 1, 1)
    return first_next - timedelta(days=1)


def add_months(d: date, months: int) -> date:
    """Same day of month `months` later, clamped to the end of shorter months."""
    index = d.year * 12 + d.month - 1 + months
    year, month = index // 12, index % 12 + 1
    return date(year, month, min(d.day, month_end(date(year, month, 1)).day))


def month_ends(first: date, last: date) -> list[date]:
    result, current = [], month_end(first)
    while current <= last:
        result.append(current)
        current = month_end(current + timedelta(days=1))
    return result


def pick_plan(rng: random.Random, exclude: str | None = None) -> str:
    while True:
        plan_id = rng.choices([p[0] for p in PLANS], PLAN_WEIGHTS)[0]
        if plan_id != exclude:
            return plan_id


def simulate_subscription(rng: random.Random, start: date, as_of: date):
    """Return the list of (date, event_type, plan_id) for one subscription."""
    plan = pick_plan(rng)
    events = [(start, "started", plan)]
    active = True
    last = start
    for month in month_ends(start, as_of):
        for attempt in range(2):
            if attempt == 1 and rng.random() > P_SECOND_EVENT:
                break
            lowest_day = last.day + 1 if (last.year, last.month) == (month.year, month.month) else 1
            if lowest_day > 28:
                break
            draw = rng.random()
            if active and draw < P_CANCEL:
                event_type, new_plan, active = "cancelled", None, False
            elif active and draw < P_CANCEL + P_CHANGE:
                event_type, new_plan = "plan_changed", pick_plan(rng, exclude=plan)
            elif not active and draw < P_REACTIVATE:
                event_type, new_plan, active = "reactivated", pick_plan(rng), True
            else:
                break
            last = date(month.year, month.month, rng.randint(lowest_day, 28))
            events.append((last, event_type, new_plan))
            if new_plan:
                plan = new_plan
    return events


def invoices_for(subscription_events, as_of: date):
    """Bill each active period at its start, then every month (or year) while it lasts."""
    invoices = []
    for index, (event_date, event_type, plan_id) in enumerate(subscription_events):
        if event_type == "cancelled":
            continue
        end = (
            subscription_events[index + 1][0]
            if index + 1 < len(subscription_events)
            else as_of + timedelta(days=1)
        )
        interval = PLAN_BY_ID[plan_id][2]
        step = 1 if interval == "monthly" else 12
        price = PLAN_BY_ID[plan_id][3]
        n = 0
        while True:
            billing_date = add_months(event_date, n * step)
            if billing_date >= end or billing_date > as_of:
                break
            invoices.append((billing_date, price))
            n += 1
    return invoices


def generate(customers: int, seed: int, as_of: date = AS_OF):
    rng = random.Random(seed)
    span = (LAST_START - FIRST_START).days
    customer_rows, subscriptions = [], []  # subscriptions: (sub_id, customer_id, events)
    for i in range(1, customers + 1):
        customer_id = f"cus_{i:05d}"
        country = rng.choices(COUNTRIES, COUNTRY_WEIGHTS)[0]
        customer_rows.append((customer_id, f"Customer {i:05d}", country))
        # Later start dates are more likely, to mimic a growing company.
        start = FIRST_START + timedelta(days=int(rng.triangular(0, span, span * 0.8)))
        starts = [start]
        if rng.random() < P_SECOND_SUBSCRIPTION:
            second = start + timedelta(days=rng.randint(30, 300))
            if second <= LAST_START:
                starts.append(second)
        for first_day in starts:
            sub_id = f"sub_{len(subscriptions) + 1:05d}"
            events = simulate_subscription(rng, first_day, as_of)
            subscriptions.append((sub_id, customer_id, events))

    flat = sorted(
        (event_date, sub_id, customer_id, event_type, plan_id)
        for sub_id, customer_id, events in subscriptions
        for event_date, event_type, plan_id in events
    )
    event_rows = [
        (f"evt_{n:06d}", sub_id, customer_id, event_date.isoformat(), event_type, plan_id or "")
        for n, (event_date, sub_id, customer_id, event_type, plan_id) in enumerate(flat, start=1)
    ]

    invoice_flat = sorted(
        (billing_date, sub_id, amount)
        for sub_id, _, events in subscriptions
        for billing_date, amount in invoices_for(events, as_of)
    )
    invoice_rows = [
        (f"inv_{n:06d}", sub_id, billing_date.isoformat(), f"{amount}.00", "EUR")
        for n, (billing_date, sub_id, amount) in enumerate(invoice_flat, start=1)
    ]
    return customer_rows, subscriptions, event_rows, invoice_rows


def expected_metrics(subscriptions, invoice_rows, as_of: date, customer_history=None):
    """Month-end metrics computed straight from the events (ground truth).

    If `customer_history` is a dict, it is filled with {customer_id: {month_end: mrr}}.
    """
    first_event = min(events[0][0] for _, _, events in subscriptions)
    months = month_ends(first_event, as_of)

    def state_at(events, day):
        current = None
        for event_date, event_type, plan_id in events:
            if event_date <= day:
                current = (event_type != "cancelled", plan_id)
        return current  # None before the first event

    previous: dict[str, tuple[bool, int] | None] = {s[0]: None for s in subscriptions}
    previous_customer: dict[str, int] = defaultdict(int)
    invoiced = defaultdict(int)
    for _, _, billing_date, amount, _ in invoice_rows:
        invoiced[month_end(date.fromisoformat(billing_date))] += int(float(amount))

    rows = []
    for m in months:
        movement = defaultdict(int)
        opening = closing = 0
        customer_closing: dict[str, int] = defaultdict(int)
        for sub_id, customer_id, events in subscriptions:
            state = state_at(events, m)
            if state is None:
                continue
            active, plan_id = state
            now = monthly_mrr(plan_id) if active else 0
            before = previous[sub_id]
            was_active = None if before is None else before[0]
            opening_sub = 0 if before is None else before[1]
            if active and was_active is None:
                kind = "new"
            elif active and not was_active:
                kind = "reactivation"
            elif not active and was_active:
                kind = "churn"
            elif now > opening_sub:
                kind = "expansion"
            elif now < opening_sub:
                kind = "contraction"
            else:
                kind = "unchanged"
            movement[kind] += now - opening_sub
            opening += opening_sub
            closing += now
            customer_closing[customer_id] += now
            previous[sub_id] = (active, now)

        active_customers = sum(1 for v in customer_closing.values() if v > 0)
        opening_active = retained = gross_retained = churned = 0
        for customer_id in customer_closing:
            before = previous_customer[customer_id]
            now = customer_closing[customer_id]
            if before > 0:
                opening_active += 1
                retained += now
                gross_retained += min(now, before)
                churned += now == 0
        for customer_id, now in customer_closing.items():
            previous_customer[customer_id] = now
            if customer_history is not None:
                customer_history.setdefault(customer_id, {})[m] = now

        rows.append(
            (
                m.isoformat(), opening, movement["new"], movement["expansion"],
                movement["contraction"], movement["churn"], movement["reactivation"],
                closing, invoiced.get(m, 0), active_customers, opening_active, churned,
                retained, gross_retained,
            )
        )
    return rows


def expected_cohorts(customer_history):
    """Cohort retention from the customer month-end MRR history (ground truth).

    A customer's cohort is the first month it has MRR. Every later month counts it
    in the cohort, and as retained when it has MRR again at month-end.
    """
    cells = defaultdict(lambda: [0, 0, 0])  # (cohort, month) -> customers, retained, mrr
    for history in customer_history.values():
        paying = [m for m, mrr in history.items() if mrr > 0]
        if not paying:
            continue
        cohort = min(paying)
        for m, mrr in history.items():
            if m >= cohort:
                cell = cells[(cohort, m)]
                cell[0] += 1
                cell[1] += mrr > 0
                cell[2] += mrr
    return [
        (cohort.isoformat(), m.isoformat(), customers, retained, mrr)
        for (cohort, m), (customers, retained, mrr) in sorted(cells.items())
    ]


EXPECTED_COHORT_HEADER = [
    "cohort_month", "month_end", "cohort_customers", "retained_customers", "cohort_mrr_eur",
]

EXPECTED_HEADER = [
    "month_end", "opening_mrr_eur", "new_mrr_eur", "expansion_mrr_eur", "contraction_mrr_eur",
    "churn_mrr_eur", "reactivation_mrr_eur", "closing_mrr_eur", "invoiced_amount_eur",
    "active_customers", "opening_active_customers", "churned_customers",
    "retained_mrr_eur", "gross_retained_mrr_eur",
]


def write_csv(path: Path, header, rows):
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def write_dataset(out_dir: Path, customers: int, seed: int, as_of: date = AS_OF) -> dict[str, int]:
    out_dir.mkdir(parents=True, exist_ok=True)
    customer_rows, subscriptions, event_rows, invoice_rows = generate(customers, seed, as_of)
    write_csv(out_dir / "customers.csv", ["customer_id", "customer_name", "country"], customer_rows)
    write_csv(
        out_dir / "plans.csv",
        ["plan_id", "plan_name", "billing_interval", "price_amount", "currency"],
        [(pid, name, interval, f"{price}.00", "EUR") for pid, name, interval, price in PLANS],
    )
    write_csv(
        out_dir / "subscription_events.csv",
        ["event_id", "subscription_id", "customer_id", "effective_date", "event_type", "plan_id"],
        event_rows,
    )
    write_csv(
        out_dir / "invoices.csv",
        ["invoice_id", "subscription_id", "invoice_date", "amount", "currency"],
        invoice_rows,
    )
    customer_history: dict[str, dict[date, int]] = {}
    write_csv(
        out_dir / "expected_monthly_metrics.csv",
        EXPECTED_HEADER,
        expected_metrics(subscriptions, invoice_rows, as_of, customer_history),
    )
    write_csv(
        out_dir / "expected_cohort_retention.csv",
        EXPECTED_COHORT_HEADER,
        expected_cohorts(customer_history),
    )
    (out_dir / "as_of_date.txt").write_text(as_of.isoformat() + "\n", encoding="utf-8")
    return {
        "customers": len(customer_rows),
        "subscriptions": len(subscriptions),
        "subscription_events": len(event_rows),
        "invoices": len(invoice_rows),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--customers", type=int, default=5000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    counts = write_dataset(args.out, args.customers, args.seed)
    for name, count in counts.items():
        print(f"{name}: {count:,}")
    print(f"written to {args.out}")


if __name__ == "__main__":
    main()
