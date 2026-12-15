-- One row per customer and month-end, with the customer's total MRR (all of its
-- subscriptions) at the start and at the end of the month.
with customer_closing as (
    select
        month_end,
        customer_id,
        sum(closing_mrr_eur) as closing_mrr_eur
    from {{ ref('int_subscription_mrr_movements') }}
    group by month_end, customer_id
)

select
    month_end,
    customer_id,
    coalesce(
        lag(closing_mrr_eur) over (partition by customer_id order by month_end),
        0
    ) as opening_mrr_eur,
    closing_mrr_eur
from customer_closing
