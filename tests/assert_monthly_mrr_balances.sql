select *
from {{ ref('fct_monthly_mrr') }}
where closing_mrr_eur is distinct from (
    opening_mrr_eur
    + new_mrr_eur
    + expansion_mrr_eur
    + contraction_mrr_eur
    + churn_mrr_eur
    + reactivation_mrr_eur
)
