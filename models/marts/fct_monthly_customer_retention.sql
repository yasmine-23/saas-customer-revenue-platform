-- Customer-level retention. Only customers with MRR at the start of the month
-- enter the retention figures, so new and reactivated customers are excluded.
--   net revenue retention   = their closing MRR / their opening MRR
--   gross revenue retention = same, but each customer is capped at its opening MRR
--   logo churn rate         = customers that ended the month with no MRR / opening customers
with base as (
    select
        month_end,
        count(*) filter (where closing_mrr_eur > 0) as active_customers,
        count(*) filter (where opening_mrr_eur > 0) as opening_active_customers,
        count(*) filter (where opening_mrr_eur > 0 and closing_mrr_eur = 0) as churned_customers,
        sum(opening_mrr_eur) as opening_mrr_eur,
        sum(case when opening_mrr_eur > 0 then closing_mrr_eur else 0 end) as retained_mrr_eur,
        sum(
            case when opening_mrr_eur > 0 then least(closing_mrr_eur, opening_mrr_eur) else 0 end
        ) as gross_retained_mrr_eur
    from {{ ref('int_customer_monthly') }}
    group by month_end
)

select
    month_end,
    cast(active_customers as integer) as active_customers,
    cast(opening_active_customers as integer) as opening_active_customers,
    cast(churned_customers as integer) as churned_customers,
    cast(opening_mrr_eur as decimal(18, 2)) as opening_mrr_eur,
    cast(retained_mrr_eur as decimal(18, 2)) as retained_mrr_eur,
    cast(gross_retained_mrr_eur as decimal(18, 2)) as gross_retained_mrr_eur,
    cast(retained_mrr_eur / nullif(opening_mrr_eur, 0) as decimal(9, 4)) as net_revenue_retention,
    cast(gross_retained_mrr_eur / nullif(opening_mrr_eur, 0) as decimal(9, 4)) as gross_revenue_retention,
    cast(
        churned_customers / nullif(opening_active_customers, 0) as decimal(9, 4)
    ) as logo_churn_rate
from base
