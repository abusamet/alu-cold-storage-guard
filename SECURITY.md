# Security

`alu-cold-storage-guard` runs fully offline: no network calls, no API keys,
no telemetry. It reads only the CSV files you pass on the command line.

Phone numbers from `lots.csv` are masked in every report and draft
(first three and last three digits only). Keep your real CSVs out of git —
the bundled `.gitignore` already excludes `lots.csv` and `withdrawals.csv`
at the repository root.

To report a vulnerability, open a GitHub issue describing the problem
without including real owner data.
