{{ config(enabled = (var('dataset') == 'reference')) }}

-- Atlas Studio starts in January, churns in March and comes back in May.
-- Northstar Labs starts in April on an annual plan (240 / 12 = 20 per month).
with expected(cohort_month, month_end, cohort_customers, retained_customers, cohort_mrr_eur) as (
    values
        (date '2026-01-31', date '2026-01-31', 1, 1, 30),
        (date '2026-01-31', date '2026-02-28', 1, 1, 50),
        (date '2026-01-31', date '2026-03-31', 1, 0,  0),
        (date '2026-01-31', date '2026-04-30', 1, 0,  0),
        (date '2026-01-31', date '2026-05-31', 1, 1, 50),
        (date '2026-01-31', date '2026-06-30', 1, 1, 30),
        (date '2026-04-30', date '2026-04-30', 1, 1, 20),
        (date '2026-04-30', date '2026-05-31', 1, 1, 20),
        (date '2026-04-30', date '2026-06-30', 1, 1, 20)
)

select
    coalesce(expected.cohort_month, actual.cohort_month) as cohort_month,
    coalesce(expected.month_end, actual.month_end) as month_end
from expected
full outer join {{ ref('fct_customer_cohort_retention') }} as actual
    on expected.cohort_month = actual.cohort_month
    and expected.month_end = actual.month_end
where expected.month_end is null
   or actual.month_end is null
   or expected.cohort_customers is distinct from actual.cohort_customers
   or expected.retained_customers is distinct from actual.retained_customers
   or expected.cohort_mrr_eur is distinct from actual.cohort_mrr_eur
