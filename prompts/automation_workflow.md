# Automation Workflow — Nightly Job-Card Audit

## Trigger
Every evening after closing (or before opening), export the shop's job
cards to `jobs.csv` with the columns in `examples/jobs.csv`.

## Steps
1. Run:
   `python -m mobile_servicing_guard audit jobs.csv --lang bn --strict`
2. If the exit code is 1, work the flagged list in this order:
   READY_UNCOLLECTED → OVERDUE → ESTIMATE_OVERRUN_NO_APPROVAL →
   REFUND_DUE → BALANCE_DUE → LONG_HELD → ADVANCE_SHORT_FOR_PART.
3. Send the generated EN/BN drafts only after a human reads them.
   Never auto-send messages to customers.
4. For JSON dashboards or spreadsheets:
   `python -m mobile_servicing_guard audit jobs.csv --format json`
5. Weekly: check `warranty_active` jobs so warranty claims are honoured
   without argument, and review technician open/overdue load.

## Guardrails
- Keep the real CSV private; reports mask phone and IMEI, the CSV does not.
- A declined job keeps only the agreed checking fee; refund the rest of
  the advance promptly.
- Phones held over 30 days (LONG_HELD) get a documented contact attempt
  before any shop policy on uncollected devices is applied.
