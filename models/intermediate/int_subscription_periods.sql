select
    event_id,
    subscription_id,
    customer_id,
    effective_date as valid_from,
    lead(effective_date) over (
        partition by subscription_id
        order by effective_date, event_id
    ) as valid_to,
    event_type,
    plan_id,
    event_type <> 'cancelled' as is_active
from {{ ref('stg_subscription_events') }}
