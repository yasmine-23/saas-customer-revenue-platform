from datetime import date

import generate_data as gd

AS_OF = date(2026, 11, 30)


def small(seed=7, customers=300):
    return gd.generate(customers, seed, AS_OF)


def test_same_seed_gives_identical_files(tmp_path):
    gd.write_dataset(tmp_path / "a", customers=200, seed=3)
    gd.write_dataset(tmp_path / "b", customers=200, seed=3)
    for path in (tmp_path / "a").iterdir():
        assert path.read_bytes() == (tmp_path / "b" / path.name).read_bytes()


def test_different_seed_gives_different_events(tmp_path):
    gd.write_dataset(tmp_path / "a", customers=200, seed=3)
    gd.write_dataset(tmp_path / "b", customers=200, seed=4)
    assert (tmp_path / "a" / "subscription_events.csv").read_bytes() != (
        tmp_path / "b" / "subscription_events.csv"
    ).read_bytes()


def test_every_subscription_follows_the_event_lifecycle():
    _, subscriptions, _, _ = small()
    for sub_id, _, events in subscriptions:
        assert events[0][1] == "started", sub_id
        for (_, previous, _), (_, current, _) in zip(events, events[1:], strict=False):
            if previous == "cancelled":
                assert current == "reactivated", sub_id
            else:
                assert current in ("plan_changed", "cancelled"), sub_id


def test_event_dates_are_increasing_and_not_after_the_as_of_date():
    _, subscriptions, _, invoices = small()
    for sub_id, _, events in subscriptions:
        dates = [e[0] for e in events]
        assert dates == sorted(set(dates)), f"{sub_id}: dates must be strictly increasing"
        assert dates[-1] <= AS_OF
    assert max(row[2] for row in invoices) <= AS_OF.isoformat()


def test_plan_is_present_exactly_when_the_subscription_is_not_cancelled():
    _, subscriptions, _, _ = small()
    for _, _, events in subscriptions:
        for _, event_type, plan_id in events:
            assert (plan_id is None) == (event_type == "cancelled")


def test_ids_are_unique():
    customers, subscriptions, events, invoices = small()
    assert len({c[0] for c in customers}) == len(customers)
    assert len({s[0] for s in subscriptions}) == len(subscriptions)
    assert len({e[0] for e in events}) == len(events)
    assert len({i[0] for i in invoices}) == len(invoices)


def test_annual_prices_divide_exactly_by_12():
    for _, _, interval, price in gd.PLANS:
        if interval == "annual":
            assert price % 12 == 0


def test_expected_metrics_are_internally_consistent():
    _, subscriptions, _, invoices = small()
    rows = gd.expected_metrics(subscriptions, invoices, AS_OF)
    assert rows[0][1] == 0  # nothing before the first month
    previous_closing = 0
    for (_, opening, new, expansion, contraction, churn, reactivation, closing, *_rest) in rows:
        assert opening == previous_closing
        assert closing == opening + new + expansion + contraction + churn + reactivation
        previous_closing = closing
    assert sum(r[8] for r in rows) == sum(int(float(i[3])) for i in invoices)


def test_expected_cohorts_are_internally_consistent():
    _, subscriptions, _, invoices = small()
    history: dict = {}
    monthly = gd.expected_metrics(subscriptions, invoices, AS_OF, history)
    rows = gd.expected_cohorts(history)
    first_months = [r for r in rows if r[0] == r[1]]
    # Every paying customer is in exactly one cohort, fully retained in its first month.
    paying = {c for c, months in history.items() if any(v > 0 for v in months.values())}
    assert sum(r[2] for r in first_months) == len(paying)
    assert all(r[3] == r[2] for r in first_months)
    # The cohort size never changes, and retention never exceeds it.
    size = {r[0]: r[2] for r in first_months}
    assert all(r[2] == size[r[0]] and 0 <= r[3] <= r[2] for r in rows)
    # At each month-end, the cohorts together hold all the MRR and all active customers.
    for month_end, *_m, closing, _inv, active, _oa, _ch, _ret, _gret in monthly:
        cells = [r for r in rows if r[1] == month_end]
        assert sum(r[4] for r in cells) == closing
        assert sum(r[3] for r in cells) == active
