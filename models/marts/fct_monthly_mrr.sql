select
    month_end,
    sum(opening_mrr_eur) as opening_mrr_eur,
    sum(case when movement_type = 'new' then mrr_change_eur else 0 end) as new_mrr_eur,
    sum(case when movement_type = 'expansion' then mrr_change_eur else 0 end) as expansion_mrr_eur,
    sum(case when movement_type = 'contraction' then mrr_change_eur else 0 end) as contraction_mrr_eur,
    sum(case when movement_type = 'churn' then mrr_change_eur else 0 end) as churn_mrr_eur,
    sum(case when movement_type = 'reactivation' then mrr_change_eur else 0 end) as reactivation_mrr_eur,
    sum(mrr_change_eur) as net_mrr_change_eur,
    sum(closing_mrr_eur) as closing_mrr_eur
from {{ ref('int_subscription_mrr_movements') }}
group by month_end
