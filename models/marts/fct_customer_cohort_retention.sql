-- Customers grouped by the month they first had MRR (their cohort), followed month by month.
--   logo_retention_rate    = cohort customers still paying at month-end / cohort size
--   revenue_retention_rate = cohort MRR at month-end / cohort MRR in its first month
-- A customer that churns and comes back counts again as retained, in its original cohort.
with customer_months as (
    select month_end, customer_id, closing_mrr_eur
    from {{ ref('int_customer_monthly') }}
),

cohorts as (
    select customer_id, min(month_end) as cohort_month
    from customer_months
    where closing_mrr_eur > 0
    group by customer_id
),

cohort_months as (
    select
        cohorts.cohort_month,
        customer_months.month_end,
        date_diff('month', cohorts.cohort_month, customer_months.month_end) as months_since_start,
        customer_months.closing_mrr_eur
    from customer_months
    join cohorts
        on customer_months.customer_id = cohorts.customer_id
        and customer_months.month_end >= cohorts.cohort_month
),

monthly as (
    select
        cohort_month,
        month_end,
        months_since_start,
        count(*) as cohort_customers,
        count(*) filter (where closing_mrr_eur > 0) as retained_customers,
        sum(closing_mrr_eur) as cohort_mrr_eur
    from cohort_months
    group by cohort_month, month_end, months_since_start
),

starting as (
    select cohort_month, cohort_mrr_eur as starting_mrr_eur
    from monthly
    where months_since_start = 0
)

select
    monthly.cohort_month,
    monthly.month_end,
    cast(monthly.months_since_start as integer) as months_since_start,
    cast(monthly.cohort_customers as integer) as cohort_customers,
    cast(monthly.retained_customers as integer) as retained_customers,
    cast(starting.starting_mrr_eur as decimal(18, 2)) as starting_mrr_eur,
    cast(monthly.cohort_mrr_eur as decimal(18, 2)) as cohort_mrr_eur,
    cast(monthly.retained_customers / monthly.cohort_customers as decimal(9, 4))
        as logo_retention_rate,
    cast(monthly.cohort_mrr_eur / nullif(starting.starting_mrr_eur, 0) as decimal(9, 4))
        as revenue_retention_rate
from monthly
join starting
    on monthly.cohort_month = starting.cohort_month
