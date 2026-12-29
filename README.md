<p align="center"><img src="assets/banner.svg" alt="alu-cold-storage-guard banner" width="100%"></p>

<h1 align="center">alu-cold-storage-guard</h1>

<p align="center"><strong>Know the rent and loan dues, the break-even gate price, and which potato lots are underwater — before the cold-store collection deadline, not after.</strong></p>

<p align="center">
<img alt="License: MIT" src="https://img.shields.io/badge/License-MIT-yellow.svg">
<img alt="CI" src="https://img.shields.io/badge/CI-GitHub%20Actions-blue.svg">
<img alt="Version" src="https://img.shields.io/badge/version-0.1.0-green.svg">
<img alt="Python" src="https://img.shields.io/badge/Python-3.10%2B-blue.svg">
<img alt="PRs Welcome" src="https://img.shields.io/badge/PRs-welcome-brightgreen.svg">
</p>

## Why This Exists

In Bangladesh, a potato lot in cold storage is a receipt (bond), a season
rent charged per kilogram on the weight that went in, often a loan taken
against the stored sacks, and a withdrawal deadline. When the gate price
falls, the arithmetic turns quietly brutal: the remaining sacks can be
worth **less than the rent plus loan dues that must be paid before the
store releases them**, so collecting the potatoes means paying cash out of
pocket — and lots sit uncollected past the deadline while everyone argues
from memory.

`alu-cold-storage-guard` audits two CSVs you control — one row per lot,
one row per withdrawal — fully offline, with no dependencies. It reports
the dues, the break-even gate price, and the record gaps. It ships **no**
government rent ceiling, market price or lending rule: every rate, price
and threshold comes from your own rows or flags, and it never tells anyone
to sell, hold, abandon or default.

## Key Features

- **Dues to collect:** season rent on weight-in minus rent paid (including
  payments made at each gate exit), plus loan principal and
  operator-recorded season interest minus repayments — and the cash needed
  per remaining sack.
- **Underwater detection:** remaining sacks valued at your recorded gate
  price versus dues; `UNDERWATER` is `CRITICAL`, with `THIN_MARGIN_OVER_DUES`
  and `LOSS_AT_GATE_PRICE` warnings before that point.
- **Break-even gate price:** total recorded cost (sacks × cost per sack +
  season rent + loan interest) spread over saleable sacks, so damaged
  sacks raise the price the rest must fetch.
- **Deadline watch:** `OVERDUE_WITHDRAWAL` and `DEADLINE_DUE_SOON`
  (operator-set window) for lots that still hold sacks.
- **Rent check:** `RENT_ABOVE_CEILING` when you pass
  `--rent-ceiling-per-kg` with a ceiling you have verified for your season.
- **Record quality:** duplicate receipt numbers within a store, duplicate
  lot IDs, more sacks out than in, withdrawals for unknown lots, missing
  receipt/rent/deadline/gate price, overpaid rent or loan, sale rows
  without a price, and weight shrinkage beyond your warning percent.
- **Reports:** text (English or Bangla labels), JSON (with per-store and
  per-owner summaries plus English/Bangla reminder drafts), and CSV.
  `--strict` exits `2` on any `CRITICAL` lot for automation. Phone numbers
  are masked in every output; Bangla digits are accepted in numeric cells.

## Architecture

<p align="center"><img src="assets/architecture.svg" alt="Architecture: lots.csv and withdrawals.csv flow into the audit engine, which emits reports and owner reminder drafts" width="100%"></p>

`lots.csv` (receipt, sacks in, rent rate, loan, deadline, gate price) and
`withdrawals.csv` (sacks/kg out, sale price, rent/loan paid at exit) are
loaded by `alu_cold_storage_guard/core.py`, audited per lot, and rendered
by `report.py` through the CLI in `cli.py`. No network calls, no database,
standard library only.

## Quick Start

Requires Python 3.10+. Clone the repository, then run the bundled
fictional example:

```bash
git clone https://github.com/abusamet/alu-cold-storage-guard.git
cd alu-cold-storage-guard
python3 -m alu_cold_storage_guard audit \
  --lots examples/lots.csv \
  --withdrawals examples/withdrawals.csv \
  --as-of 2026-12-28 \
  --rent-ceiling-per-kg 6
```

Verified output:

```text
Potato cold-storage lot audit
L-101 (Example Cold Storage, receipt R-9001) verdict=OK sacks left=150 dues to collect Tk=102,000.00 gate Tk/sack=1,600.00 net if collect+sell Tk=138,000.00 break-even Tk/sack=1,360.00 flags=none
L-102 (Example Cold Storage, receipt R-9002) verdict=CRITICAL sacks left=100 dues to collect Tk=109,500.00 gate Tk/sack=800.00 net if collect+sell Tk=-29,500.00 break-even Tk/sack=1,545.00 flags=RENT_ABOVE_CEILING,UNDERWATER,LOSS_AT_GATE_PRICE,OVERDUE_WITHDRAWAL
L-103 (North Example Store, receipt R-9003) verdict=WATCH sacks left=30 dues to collect Tk=0.00 gate Tk/sack=2,700.00 net if collect+sell Tk=81,000.00 break-even Tk/sack=2,075.00 flags=DEADLINE_DUE_SOON
Summary: lots=3 critical=1 watch=1 ok=1 sacks_remaining=280 dues_tk=211,500.00
```

Other formats and options:

```bash
python3 -m alu_cold_storage_guard audit --lots examples/lots.csv --withdrawals examples/withdrawals.csv --format json
python3 -m alu_cold_storage_guard audit --lots examples/lots.csv --withdrawals examples/withdrawals.csv --lang bn --strict
python3 -m pytest -q   # 20 tests
```

### Input columns

`lots.csv`: `lot_id, receipt_no, owner_name, phone, store_name, chamber,
variety, purpose` (`food`/`seed`), `stored_date, sacks_in, kg_per_sack,
cost_per_sack` (production/purchase plus other cost per sack stored),
`rent_per_kg` (season rate the store charges), `rent_paid, loan_taken,
loan_interest_pct` (percent for the season, as recorded), `loan_repaid,
withdrawal_deadline, sacks_damaged, gate_price_per_sack` (current offer).
Leave unknown cells empty — the audit flags what is missing instead of
guessing.

`withdrawals.csv`: `lot_id, date, sacks_out, kg_out,
sale_price_per_sack, rent_paid, loan_repaid` (payments made at that exit).

## Agentic Prompts & Automation

- [`prompts/system_agent.md`](prompts/system_agent.md) — a guardrailed
  system prompt for an AI assistant that explains audit output to a farmer
  or trader without inventing prices, ceilings or sell/hold advice.
- [`prompts/automation_workflow.md`](prompts/automation_workflow.md) — a
  weekly in-season check using `--format json --strict` so a `CRITICAL`
  lot blocks a collection trip until a human reads the flags.

## Honest Limitations

- Season rent is modelled as charged on the full weight that went in,
  matching how receipts are commonly written. If your store prorates rent
  on early withdrawal, record the actual rent paid and treat `rent_due`
  as an upper bound.
- Loan interest is a flat season percent you record; the tool does not
  model daily interest, compounding, penalties or rescheduling.
- The underwater and break-even figures are only as current as the gate
  price you typed in. The tool fetches no market price and predicts none.
- Shrinkage compares recorded kg-out against sacks-out × kg-per-sack;
  weighing practice differs by store, so the warning percent is yours.
- This is arithmetic and record-keeping help, not legal, lending or
  trading advice.

## Roadmap

- Chamber capacity view (sacks remaining per chamber against your limit).
- Seed-lot germination-date reminder field alongside the deadline.
- Optional per-owner statement export combining all of an owner's lots.

## Contributing

Issues and pull requests are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md).
Keep it offline and dependency-free, and never hard-code a rent ceiling,
market price or sell/hold recommendation.

## License

MIT — see [LICENSE](LICENSE). Copyright (c) 2026 Abu Samet Ibna Haque.
