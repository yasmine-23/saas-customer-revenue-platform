{{ config(enabled = (var('dataset') == 'generated')) }}

-- scripts/generate_data.py computes the expected figures in plain Python from the
-- generated events. Any difference means the dbt models or the generator are wrong.
with actual as (
    select
        mrr.month_end,
        mrr.opening_mrr_eur,
        mrr.new_mrr_eur,
        mrr.expansion_mrr_eur,
        mrr.contraction_mrr_eur,
        mrr.churn_mrr_eur,
        mrr.reactivation_mrr_eur,
        mrr.closing_mrr_eur,
        revenue.invoiced_amount_eur,
        retention.active_customers,
        retention.opening_active_customers,
        retention.churned_customers,
        retention.retained_mrr_eur,
        retention.gross_retained_mrr_eur
    from {{ ref('fct_monthly_mrr') }} as mrr
    join {{ ref('fct_monthly_revenue') }} as revenue using (month_end)
    join {{ ref('fct_monthly_customer_retention') }} as retention using (month_end)
),

expected as (
    select
        cast(month_end as date) as month_end,
        cast(opening_mrr_eur as decimal(18, 2)) as opening_mrr_eur,
        cast(new_mrr_eur as decimal(18, 2)) as new_mrr_eur,
        cast(expansion_mrr_eur as decimal(18, 2)) as expansion_mrr_eur,
        cast(contraction_mrr_eur as decimal(18, 2)) as contraction_mrr_eur,
        cast(churn_mrr_eur as decimal(18, 2)) as churn_mrr_eur,
        cast(reactivation_mrr_eur as decimal(18, 2)) as reactivation_mrr_eur,
        cast(closing_mrr_eur as decimal(18, 2)) as closing_mrr_eur,
        cast(invoiced_amount_eur as decimal(18, 2)) as invoiced_amount_eur,
        cast(active_customers as bigint) as active_customers,
        cast(opening_active_customers as bigint) as opening_active_customers,
        cast(churned_customers as bigint) as churned_customers,
        cast(retained_mrr_eur as decimal(18, 2)) as retained_mrr_eur,
        cast(gross_retained_mrr_eur as decimal(18, 2)) as gross_retained_mrr_eur
    from {{ source('raw', 'expected_monthly_metrics') }}
)

(select 'dbt_only' as origin, * from actual except select 'dbt_only', * from expected)
union all
(select 'expected_only' as origin, * from expected except select 'expected_only', * from actual)
