select
    monthly.month_end,
    customers.country,
    cast(sum(monthly.closing_mrr_eur) as decimal(18, 2)) as closing_mrr_eur,
    cast(count(*) filter (where monthly.closing_mrr_eur > 0) as integer) as active_customers,
    cast(
        sum(monthly.closing_mrr_eur)
        / nullif(count(*) filter (where monthly.closing_mrr_eur > 0), 0) as decimal(18, 2)
    ) as arpa_eur
from {{ ref('int_customer_monthly') }} as monthly
join {{ ref('stg_customers') }} as customers
    on monthly.customer_id = customers.customer_id
group by monthly.month_end, customers.country
