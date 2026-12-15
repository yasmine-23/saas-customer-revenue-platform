{{ config(enabled = (var('dataset') == 'generated')) }}

-- Cohort figures recomputed in plain Python by scripts/generate_data.py.
with actual as (
    select cohort_month, month_end, cohort_customers, retained_customers, cohort_mrr_eur
    from {{ ref('fct_customer_cohort_retention') }}
),

expected as (
    select
        cast(cohort_month as date) as cohort_month,
        cast(month_end as date) as month_end,
        cast(cohort_customers as integer) as cohort_customers,
        cast(retained_customers as integer) as retained_customers,
        cast(cohort_mrr_eur as decimal(18, 2)) as cohort_mrr_eur
    from {{ source('raw', 'expected_cohort_retention') }}
)

(select 'dbt_only' as origin, * from actual except select 'dbt_only', * from expected)
union all
(select 'expected_only' as origin, * from expected except select 'expected_only', * from actual)
