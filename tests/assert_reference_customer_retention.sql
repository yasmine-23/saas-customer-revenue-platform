{{ config(enabled = (var('dataset') == 'reference')) }}

with expected(
    month_end, active_customers, opening_active_customers, churned_customers,
    retained_mrr_eur, gross_retained_mrr_eur
) as (
    values
        (date '2026-01-31', 1, 0, 0,  0,  0),
        (date '2026-02-28', 1, 1, 0, 50, 30),
        (date '2026-03-31', 0, 1, 1,  0,  0),
        (date '2026-04-30', 1, 0, 0,  0,  0),
        (date '2026-05-31', 2, 1, 0, 20, 20),
        (date '2026-06-30', 2, 2, 0, 50, 50)
)

select
    coalesce(expected.month_end, actual.month_end) as month_end
from expected
full outer join {{ ref('fct_monthly_customer_retention') }} as actual
    on expected.month_end = actual.month_end
where expected.month_end is null
   or actual.month_end is null
   or expected.active_customers is distinct from actual.active_customers
   or expected.opening_active_customers is distinct from actual.opening_active_customers
   or expected.churned_customers is distinct from actual.churned_customers
   or expected.retained_mrr_eur is distinct from actual.retained_mrr_eur
   or expected.gross_retained_mrr_eur is distinct from actual.gross_retained_mrr_eur
