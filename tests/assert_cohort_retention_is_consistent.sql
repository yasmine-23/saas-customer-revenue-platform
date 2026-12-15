-- Every customer that ever paid belongs to exactly one cohort, the cohort size never
-- changes over time, the first month retains everybody, and nobody is retained twice.
with first_month as (
    select *
    from {{ ref('fct_customer_cohort_retention') }}
    where months_since_start = 0
),

paying_customers as (
    select count(distinct customer_id) as customers
    from {{ ref('int_customer_monthly') }}
    where closing_mrr_eur > 0
)

select 'cohort sizes do not add up to paying customers' as problem, null as cohort_month
from paying_customers
where customers is distinct from (select sum(cohort_customers) from first_month)
union all
select 'first month does not retain every customer', cohort_month
from first_month
where retained_customers <> cohort_customers or revenue_retention_rate <> 1
union all
select 'cohort size changes or retention exceeds the cohort', cohort.cohort_month
from {{ ref('fct_customer_cohort_retention') }} as cohort
join first_month using (cohort_month)
where cohort.cohort_customers <> first_month.cohort_customers
   or cohort.retained_customers > cohort.cohort_customers
   or cohort.months_since_start <> date_diff('month', cohort.cohort_month, cohort.month_end)
