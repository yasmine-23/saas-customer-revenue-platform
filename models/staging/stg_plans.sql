select
    plan_id,
    plan_name,
    billing_interval,
    cast(price_amount as decimal(12, 2)) as price_amount,
    currency
from {{ source('raw', 'plans') }}
