select
    month_end,
    cast(sum(opening_mrr_eur) as decimal(18, 2)) as opening_mrr_eur,
    cast(sum(case when movement_type = 'new' then mrr_change_eur else 0 end) as decimal(18, 2))
        as new_mrr_eur,
    cast(sum(case when movement_type = 'expansion' then mrr_change_eur else 0 end) as decimal(18, 2))
        as expansion_mrr_eur,
    cast(sum(case when movement_type = 'contraction' then mrr_change_eur else 0 end) as decimal(18, 2))
        as contraction_mrr_eur,
    cast(sum(case when movement_type = 'churn' then mrr_change_eur else 0 end) as decimal(18, 2))
        as churn_mrr_eur,
    cast(sum(case when movement_type = 'reactivation' then mrr_change_eur else 0 end) as decimal(18, 2))
        as reactivation_mrr_eur,
    cast(sum(mrr_change_eur) as decimal(18, 2)) as net_mrr_change_eur,
    cast(sum(closing_mrr_eur) as decimal(18, 2)) as closing_mrr_eur
from {{ ref('int_subscription_mrr_movements') }}
group by month_end
