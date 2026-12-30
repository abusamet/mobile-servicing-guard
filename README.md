<p align="center"><img src="assets/banner.svg" alt="mobile-servicing-guard banner" width="100%"></p>

# mobile-servicing-guard

**Offline job-card audit for Bangladesh mobile servicing shops — catch estimate overruns, short advances, overdue and uncollected phones, and warranty windows before they become counter arguments.**

<p align="center">
  <img src="https://img.shields.io/badge/license-MIT-green" alt="License MIT">
  <img src="https://img.shields.io/badge/CI-GitHub%20Actions-blue" alt="CI">
  <img src="https://img.shields.io/badge/version-0.1.0-orange" alt="Version 0.1.0">
  <img src="https://img.shields.io/badge/python-%3E%3D3.9-blue" alt="Python >=3.9">
  <img src="https://img.shields.io/badge/PRs-welcome-brightgreen" alt="PRs Welcome">
</p>

## Why This Exists

A mobile repair shop loses money in small, quiet ways: a phone sitting on
the shelf for 40 days, a part ordered against a tiny advance, a final bill
higher than what the customer approved, a ready phone nobody collected, a
declined job whose advance was never refunded. Almost every counter
argument — *"the screen was fine when I gave it"*, *"you said 1,500"*,
*"what did you change?"* — is settled by one habit: a job card for every
phone, filled in at the counter.

`mobile-servicing-guard` audits that job-card sheet. Export it to CSV, run
one command, and get every risky job flagged with a ready-to-send English
or Bangla customer message. It is fully offline, standard-library only,
and masks phone numbers and IMEIs in every report.

## Key Features

- **Overdue & uncollected phones** — `OVERDUE`, `READY_UNCOLLECTED`, and
  `LONG_HELD` (open over 30 days, configurable) flags.
- **Estimate overruns** — `ESTIMATE_OVERRUN_NO_APPROVAL` when the final
  bill exceeds the customer's approved maximum (or the estimate).
- **Advance discipline** — `ADVANCE_SHORT_FOR_PART` when a part is ordered
  but the advance is below a configurable share of the estimate
  (default 50%).
- **Money owed both ways** — `BALANCE_DUE` after delivery and
  `REFUND_DUE` on declined / returned-unrepaired jobs (advance minus the
  agreed checking fee), plus `DECLINED_NOT_RETURNED`.
- **Job-card hygiene** — `MISSING_IMEI`, `IMEI_INVALID` (not 15 digits),
  `MISSING_CONDITION_NOTE`, `NO_ESTIMATE`, `NO_PROMISED_DATE`,
  `DUPLICATE_JOB_ID`, and `DUPLICATE_OPEN_IMEI` (same phone, two open jobs).
- **Repair-warranty windows** — `WARRANTY_ACTIVE` / `WARRANTY_EXPIRED`
  from delivery date + warranty days, so claims are honoured without debate.
- **Technician load** — open and overdue jobs per technician.
- **EN/BN customer drafts** — ready-for-collection, delay apology,
  approval-for-extra-cost, and refund messages.
- **Text, JSON, or CSV output**, `--strict` exit code for automation,
  phone/IMEI masking everywhere.

## Architecture

<p align="center"><img src="assets/architecture.svg" alt="Architecture diagram" width="100%"></p>

Flow: job-cards CSV → audit engine (rules + identifier masking) → flagged
jobs, EN/BN drafts, and text/JSON/CSV reports. No network, no database,
no third-party dependencies.

## Quick Start

Requires Python 3.9+. Clone the repo, then:

```bash
python -m mobile_servicing_guard audit examples/jobs.csv --as-of 2026-12-30
```

Verified output on the bundled fictional sample:

```text
Mobile Servicing Guard — audit as of 2026-12-30
Jobs: 8 total, 5 open, 7 flagged
By status: {'checking': 1, 'declined': 1, 'delivered': 2, 'ready': 1, 'received': 1, 'repairing': 1, 'waiting_part': 1}
Overdue: 1 | Ready uncollected: 1 | Long held: 1
Estimate overruns without approval: 1
Balance due: Tk 1700 | Refund due: Tk 800 | Advance held (open): Tk 6500
Repair warranties still active: 2

Flagged jobs:
- JC-102 Sharmin Akter ***0002 Redmi Note 12 IMEI ***222 [ready] READY_UNCOLLECTED
    draft: Hello Sharmin Akter, your Redmi Note 12 repair is ready for collection. Balance to pay: Tk 800. Job no JC-102.
- JC-104 Nusrat Jahan ***0004 Realme C55 IMEI ***444 [delivered] ESTIMATE_OVERRUN_NO_APPROVAL, BALANCE_DUE
```

More options:

```bash
# Bangla customer drafts
python -m mobile_servicing_guard audit examples/jobs.csv --as-of 2026-12-30 --lang bn

# JSON for a dashboard, CSV for a spreadsheet
python -m mobile_servicing_guard audit examples/jobs.csv --format json
python -m mobile_servicing_guard audit examples/jobs.csv --format csv

# Fail a nightly job when anything is flagged
python -m mobile_servicing_guard audit jobs.csv --strict
```

### CSV columns

`job_id, customer, phone, device, imei, fault, technician, received_date,
promised_date, status, estimate_tk, approved_max_tk, advance_tk, final_tk,
paid_tk, checking_fee_tk, parts, condition_noted, accessories,
delivered_date, warranty_days`

Statuses: `received`, `checking`, `waiting_part`, `repairing`, `ready`,
`delivered`, `declined`, `returned_unrepaired`. Dates are `YYYY-MM-DD`.
See `examples/jobs.csv` — all sample data is fictional.

## Agentic Prompts & Automation

- [`prompts/system_agent.md`](prompts/system_agent.md) — a ready-to-use
  system prompt for an AI counter assistant: job-card discipline, approval
  before extra cost, never recording customer PINs, language mirroring.
- [`prompts/automation_workflow.md`](prompts/automation_workflow.md) — a
  nightly audit workflow: flag priority order, human-reviewed drafts,
  warranty and uncollected-phone guardrails.

## Limitations

- This is an audit tool, not a POS: it reads a CSV you maintain; it does
  not store jobs, print slips, or message customers by itself.
- IMEI validation is format-only (15 digits); it does not verify that a
  device is genuine or not reported lost.
- Warranty and checking-fee rules are whatever your shop writes on the
  card — the tool only compares dates and amounts you supply.
- Not published on PyPI; run it from a clone.

## Roadmap

- Parts-stock reconciliation (part leaves stock at delivery).
- Repeat-repair detection inside the warranty window.
- Printable bilingual job-card slip from a single CSV row.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Tests: `python -m pytest tests -q`
(24 tests). Please never commit real customer data.

## License

MIT — see [LICENSE](LICENSE). Copyright (c) 2026 Abu Samet Ibna Haque.
