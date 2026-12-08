with periods as (
    select *
    from {{ ref('int_subscription_periods') }}
),

month_bounds as (
    select
        date_trunc('month', min(valid_from)) as first_month,
        date_trunc('month', max(valid_from)) as last_month
    from periods
),

months as (
    select last_day(month_start) as month_end
    from month_bounds
    cross join lateral generate_series(
        first_month, last_month, interval '1 month'
    ) as calendar(month_start)
)

select
    months.month_end,
    periods.subscription_id,
    periods.customer_id,
    periods.plan_id,
    periods.is_active,
    cast(
        case
            when not periods.is_active then 0
            when plans.billing_interval = 'annual' then plans.price_amount / 12
            when plans.billing_interval = 'monthly' then plans.price_amount
        end as decimal(12, 2)
    ) as closing_mrr_eur
from months
join periods
    on periods.valid_from <= months.month_end
    and (periods.valid_to > months.month_end or periods.valid_to is null)
left join {{ ref('stg_plans') }} as plans
    on periods.plan_id = plans.plan_id
