-- Splitting MRR by country must not change the total.
select
    total.month_end,
    total.closing_mrr_eur as total_mrr_eur,
    by_country.closing_mrr_eur as country_sum_mrr_eur
from {{ ref('fct_monthly_mrr') }} as total
left join (
    select month_end, sum(closing_mrr_eur) as closing_mrr_eur, sum(active_customers) as active_customers
    from {{ ref('fct_monthly_mrr_by_country') }}
    group by month_end
) as by_country using (month_end)
left join {{ ref('fct_monthly_customer_retention') }} as retention using (month_end)
where total.closing_mrr_eur is distinct from by_country.closing_mrr_eur
   or retention.active_customers is distinct from by_country.active_customers
