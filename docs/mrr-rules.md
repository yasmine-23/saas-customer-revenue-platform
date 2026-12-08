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
