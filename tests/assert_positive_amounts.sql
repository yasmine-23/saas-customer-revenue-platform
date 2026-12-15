select 'invoice' as source, invoice_id as id, amount as value
from {{ ref('stg_invoices') }}
where amount <= 0
union all
select 'plan', plan_id, price_amount
from {{ ref('stg_plans') }}
where price_amount <= 0
