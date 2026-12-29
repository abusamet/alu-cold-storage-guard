# Changelog

## v0.1.0 — 2026-12-28

- Initial release.
- Offline audit of potato cold-storage lots from `lots.csv` and
  `withdrawals.csv`: season rent on weight-in, rent/loan dues to collect,
  cash needed per remaining sack, underwater-lot detection at the current
  gate price, break-even gate price per sack, withdrawal-deadline flags,
  duplicate-receipt and more-out-than-in record checks, weight-shrinkage
  warnings, and rent-above-operator-ceiling flags.
- Text (English/Bangla labels), JSON and CSV reports; `--strict` exit code
  for automation; English and Bangla owner reminder drafts (draft only,
  nothing is sent); phone numbers masked in all output.
- Bangla digits accepted in numeric CSV cells. 20 tests, MIT licence.
