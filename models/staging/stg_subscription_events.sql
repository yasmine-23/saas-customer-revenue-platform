select
    event_id,
    subscription_id,
    customer_id,
    cast(effective_date as date) as effective_date,
    event_type,
    plan_id
from {{ source('raw', 'subscription_events') }}
