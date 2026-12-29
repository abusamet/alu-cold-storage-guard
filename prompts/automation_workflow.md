# Automation Workflow — Weekly Lot Check

Run the audit every week during the storage season so an underwater or
overdue lot surfaces while there is still time to act.

## Steps

1. Export or update `lots.csv` (one row per receipt) and
   `withdrawals.csv` (one row per gate exit) from the store notebook.
   Keep these files private; never commit them.
2. Record today's gate offer per lot in `gate_price_per_sack`. A stale
   gate price makes the underwater check meaningless, so date your note.
3. Run the audit in JSON with `--strict` so automation can branch:

   ```bash
   python3 -m alu_cold_storage_guard audit \
     --lots lots.csv --withdrawals withdrawals.csv \
     --rent-ceiling-per-kg 6 \
     --format json --strict > audit.json
   echo "exit=$?"   # 2 = at least one CRITICAL lot or file problem
   ```

   Set `--rent-ceiling-per-kg` only to a ceiling you have verified for
   your season and district; the tool ships none.
4. On exit `2`, a human reads the `CRITICAL` lots first
   (`UNDERWATER`, `OVERDUE_WITHDRAWAL`, `MORE_OUT_THAN_IN`,
   `DUPLICATE_RECEIPT`) before any collection trip is planned.
5. Review the English/Bangla reminder drafts in the JSON `drafts` array,
   edit them, and send them yourself. Nothing is sent automatically.
6. Fix record gaps the audit names (missing receipt number, rent rate or
   deadline) in the notebook the same day, while the receipt is at hand.
