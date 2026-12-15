-- The monthly calendar stops at the as-of date. Later rows would be left out of the reports.
select 'event' as source, event_id as id, effective_date as event_date
from {{ ref('stg_subscription_events') }}
cross join {{ source('raw', 'dataset_meta') }} as meta
where effective_date > cast(meta.as_of_date as date)
union all
select 'invoice', invoice_id, invoice_date
from {{ ref('stg_invoices') }}
cross join {{ source('raw', 'dataset_meta') }} as meta
where invoice_date > cast(meta.as_of_date as date)
