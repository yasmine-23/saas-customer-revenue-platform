-- A started, changed or reactivated subscription without a plan would be ignored in MRR.
-- The relationships test skips null plan ids, so it is checked here.
select event_id, subscription_id, event_type
from {{ ref('stg_subscription_events') }}
where (event_type <> 'cancelled' and plan_id is null)
   or (event_type = 'cancelled' and plan_id is not null)
