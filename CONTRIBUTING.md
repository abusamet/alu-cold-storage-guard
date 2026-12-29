# Contributing

Issues and pull requests are welcome.

- Keep the tool offline and dependency-free (Python standard library only).
- Every rate, price, deadline and threshold must come from the operator's
  own CSV rows or CLI flags. Never hard-code a government rent ceiling, a
  market price, or a lending rule as if it were universal.
- Never add advice to sell, hold, abandon or default on a lot. The tool
  reports arithmetic and record gaps; the decision stays with the owner.
- Sample data must be obviously fictional. Never commit real owner names,
  phone numbers, receipt numbers or store ledgers.
- Add a test for every new flag or calculation, and run
  `python3 -m pytest -q` before opening a pull request.
