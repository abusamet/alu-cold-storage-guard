# SPDX-License-Identifier: MIT
"""Command line entry point: ``python3 -m alu_cold_storage_guard audit ...``"""

from __future__ import annotations

import argparse
import sys
from datetime import date

from .core import audit, load_lots, load_withdrawals
from .report import render_csv, render_json, render_text


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="alu-cold-storage-guard",
        description="Audit Bangladesh potato cold-storage lots offline from CSV.",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("audit", help="audit lots against withdrawals")
    run.add_argument("--lots", required=True, help="path to lots.csv")
    run.add_argument("--withdrawals", help="path to withdrawals.csv (optional)")
    run.add_argument("--as-of", help="audit date YYYY-MM-DD (default: today)")
    run.add_argument("--format", choices=["text", "json", "csv"], default="text")
    run.add_argument("--lang", choices=["en", "bn"], default="en")
    run.add_argument(
        "--rent-ceiling-per-kg",
        type=float,
        help="operator-set rent ceiling in Tk/kg; lots charged above it are flagged",
    )
    run.add_argument("--due-soon-days", type=int, default=30)
    run.add_argument("--shrinkage-warn-pct", type=float, default=5.0)
    run.add_argument(
        "--strict",
        action="store_true",
        help="exit 2 when any lot is CRITICAL or a file-level problem exists",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    as_of = date.fromisoformat(args.as_of) if args.as_of else date.today()
    lots = load_lots(args.lots)
    withdrawals = load_withdrawals(args.withdrawals) if args.withdrawals else []
    audits, problems = audit(
        lots,
        withdrawals,
        as_of=as_of,
        rent_ceiling_per_kg=args.rent_ceiling_per_kg,
        due_soon_days=args.due_soon_days,
        shrinkage_warn_pct=args.shrinkage_warn_pct,
    )
    if args.format == "json":
        sys.stdout.write(render_json(audits, problems))
    elif args.format == "csv":
        sys.stdout.write(render_csv(audits))
    else:
        sys.stdout.write(render_text(audits, problems, lang=args.lang))
    if args.strict and (problems or any(a.verdict == "CRITICAL" for a in audits)):
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
