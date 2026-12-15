{{ config(enabled = (var('dataset') == 'reference')) }}

with expected(month_end, invoiced_amount_eur) as (
    values
        (date '2026-01-31',  30),
        (date '2026-02-28',  45),
        (date '2026-03-31',   0),
        (date '2026-04-30', 240),
        (date '2026-05-31',  50),
        (date '2026-06-30',  30)
)

select
    coalesce(expected.month_end, actual.month_end) as month_end,
    expected.invoiced_amount_eur as expected_amount_eur,
    actual.invoiced_amount_eur as actual_amount_eur
from expected
full outer join {{ ref('fct_monthly_revenue') }} as actual
    on expected.month_end = actual.month_end
where expected.month_end is null
   or actual.month_end is null
   or expected.invoiced_amount_eur is distinct from actual.invoiced_amount_eur
