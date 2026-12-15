-- Each subscription must follow: started -> (plan_changed)* -> cancelled -> reactivated -> ...
-- An unexpected order (for example a plan change after a cancellation) would silently
-- distort MRR, so it stops the build.
with ordered as (
    select
        event_id,
        subscription_id,
        event_type,
        lag(event_type) over (
            partition by subscription_id order by effective_date, event_id
        ) as previous_type
    from {{ ref('stg_subscription_events') }}
)

select *
from ordered
where (previous_type is null and event_type <> 'started')
   or (previous_type is not null and event_type = 'started')
   or (previous_type = 'cancelled' and event_type <> 'reactivated')
   or (previous_type in ('started', 'plan_changed', 'reactivated')
       and event_type not in ('plan_changed', 'cancelled'))
