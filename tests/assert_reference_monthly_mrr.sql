{{ config(enabled = (var('dataset') == 'reference')) }}

with expected(month_end, opening_mrr_eur, net_mrr_change_eur, closing_mrr_eur) as (
    values
        (date '2026-01-31',  0,  30, 30),
        (date '2026-02-28', 30,  20, 50),
        (date '2026-03-31', 50, -50,  0),
        (date '2026-04-30',  0,  20, 20),
        (date '2026-05-31', 20,  50, 70),
        (date '2026-06-30', 70, -20, 50)
),

actual as (
    select month_end, opening_mrr_eur, net_mrr_change_eur, closing_mrr_eur
    from {{ ref('fct_monthly_mrr') }}
)

select
    coalesce(expected.month_end, actual.month_end) as month_end,
    expected.closing_mrr_eur as expected_closing_mrr_eur,
    actual.closing_mrr_eur as actual_closing_mrr_eur
from expected
full outer join actual
    on expected.month_end = actual.month_end
where expected.month_end is null
   or actual.month_end is null
   or expected.opening_mrr_eur is distinct from actual.opening_mrr_eur
   or expected.net_mrr_change_eur is distinct from actual.net_mrr_change_eur
   or expected.closing_mrr_eur is distinct from actual.closing_mrr_eur
