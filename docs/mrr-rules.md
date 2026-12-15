# Monthly Recurring Revenue Rules

## Metric definition

- MRR is the monthly recurring value of subscriptions active at the end of each calendar month.
- Events take effect on their effective date.
- Opening MRR equals the previous month's closing MRR.
- Closing MRR equals opening MRR plus the net movement for the month.
- Amounts are in EUR. For an annual plan, divide the annual recurring price by 12.
- Track invoiced amounts separately from MRR.

## Reference scenario

| Effective date | Subscription | Event | Plan |
| --- | --- | --- | --- |
| 2026-01-10 | sub_001 | Started | Basic at EUR 30/month |
| 2026-02-15 | sub_001 | Upgraded | Pro at EUR 50/month |
| 2026-03-01 | sub_001 | Cancelled | |

## Expected results

| Month | Opening MRR (EUR) | Movement | Change (EUR) | Closing MRR (EUR) |
| --- | ---: | --- | ---: | ---: |
| 2026-01 | 0 | new | +30 | 30 |
| 2026-02 | 30 | expansion | +20 | 50 |
| 2026-03 | 50 | churn | -50 | 0 |

## Reporting calendar

The monthly calendar runs from the month of the first event to the month of the dataset's
as-of date (`data/<dataset>/as_of_date.txt`). A subscription that is still active keeps
contributing to every month up to that date, even if its last event is older.

## Customer-level metrics

MRR is summed per customer (a customer can hold several subscriptions). Only customers with
MRR at the start of the month enter the retention figures, so new and reactivated customers
are excluded.

| Metric | Definition |
|---|---|
| Net revenue retention | closing MRR of the customers active at month start / their opening MRR |
| Gross revenue retention | same, but each customer is capped at its opening MRR (no expansion) |
| Logo churn rate | customers active at month start with no MRR at month end / customers active at month start |
| ARPA | closing MRR / active customers, by country |

A month with no opening MRR has no retention ratio (the value is null).

## Cohort retention

A customer's cohort is the month-end of its first month with MRR. For each later month:

| Metric | Definition |
|---|---|
| Cohort customers | customers of the cohort (constant over time) |
| Retained customers | cohort customers with MRR at month-end; a customer that churned and came back counts again |
| Logo retention rate | retained customers / cohort customers |
| Revenue retention rate | cohort MRR at month-end / cohort MRR in its first month (can exceed 1) |

Reference dataset: Atlas Studio (January cohort) is retained in January, February, May and
June; Northstar Labs (April cohort) is retained every month from April.

