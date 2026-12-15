with current_and_previous as (
    select
        month_end,
        subscription_id,
        customer_id,
        is_active,
        closing_mrr_eur,
        lag(closing_mrr_eur, 1, 0) over subscription_history as opening_mrr_eur,
        lag(is_active) over subscription_history as was_active
    from {{ ref('int_subscription_monthly') }}
    window subscription_history as (
        partition by subscription_id
        order by month_end
    )
)

select
    month_end,
    subscription_id,
    customer_id,
    opening_mrr_eur,
    closing_mrr_eur,
    closing_mrr_eur - opening_mrr_eur as mrr_change_eur,
    case
        when is_active and was_active is null then 'new'
        when is_active and not was_active then 'reactivation'
        when not is_active and was_active then 'churn'
        when closing_mrr_eur > opening_mrr_eur then 'expansion'
        when closing_mrr_eur < opening_mrr_eur then 'contraction'
        else 'unchanged'
    end as movement_type
from current_and_previous
