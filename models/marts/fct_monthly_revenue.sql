with monthly_invoices as (
    select
        last_day(invoice_date) as month_end,
        sum(amount) as invoiced_amount_eur
    from {{ ref('stg_invoices') }}
    group by last_day(invoice_date)
)

select
    coalesce(mrr.month_end, invoices.month_end) as month_end,
    mrr.closing_mrr_eur,
    cast(coalesce(invoices.invoiced_amount_eur, 0) as decimal(18, 2)) as invoiced_amount_eur
from {{ ref('fct_monthly_mrr') }} as mrr
full outer join monthly_invoices as invoices
    on mrr.month_end = invoices.month_end
