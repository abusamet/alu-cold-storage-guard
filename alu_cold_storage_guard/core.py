# SPDX-License-Identifier: MIT
"""Offline audit engine for Bangladesh potato cold-storage lots.

A "lot" is one owner's sacks stored under one receipt (bond) in one cold
store for one season. The engine reads two CSVs the operator controls --
``lots.csv`` (what went in, rent rate, loan taken against the stock,
withdrawal deadline) and ``withdrawals.csv`` (what came out, at what gate
price) -- and answers the questions that decide whether collecting the
potatoes still makes sense:

* How much rent and loan is still due before the gate will release sacks?
* At today's gate price, is the remaining stock worth more than those
  dues, or is the lot *underwater* (collecting costs cash out of pocket)?
* What gate price per sack breaks even on the whole lot?
* Which lots are past, or near, their withdrawal deadline?
* Do the records agree with themselves (duplicate receipts, more sacks
  out than in, unexplained weight shrinkage)?

Every rate, price, deadline and threshold comes from the operator's own
rows or flags. The tool ships no government rent ceiling, no market price
and no lending rule, and it never tells anyone to sell, hold or default.
"""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

BN_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")


def _num(value: str | None) -> float | None:
    if value is None:
        return None
    text = value.strip().translate(BN_DIGITS).replace(",", "")
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def _int(value: str | None) -> int | None:
    number = _num(value)
    return None if number is None else int(number)


def _date(value: str | None) -> date | None:
    if not value or not value.strip():
        return None
    try:
        return date.fromisoformat(value.strip())
    except ValueError:
        return None


def mask_phone(phone: str) -> str:
    digits = re.sub(r"\D", "", phone or "")
    if len(digits) < 7:
        return "***" if digits else ""
    return digits[:3] + "***" + digits[-3:]


@dataclass
class Lot:
    lot_id: str
    receipt_no: str = ""
    owner_name: str = ""
    phone: str = ""
    store_name: str = ""
    chamber: str = ""
    variety: str = ""
    purpose: str = "food"  # food | seed
    stored_date: date | None = None
    sacks_in: int | None = None
    kg_per_sack: float | None = None
    cost_per_sack: float | None = None  # purchase/production + other, per sack in
    rent_per_kg: float | None = None  # season rent rate charged by the store
    rent_paid: float = 0.0
    loan_taken: float = 0.0
    loan_interest_pct: float = 0.0  # percent for the season, operator-recorded
    loan_repaid: float = 0.0
    withdrawal_deadline: date | None = None
    sacks_damaged: int = 0
    gate_price_per_sack: float | None = None  # current offer at the store gate


@dataclass
class Withdrawal:
    lot_id: str
    date: date | None = None
    sacks_out: int = 0
    kg_out: float | None = None
    sale_price_per_sack: float | None = None
    rent_paid: float = 0.0
    loan_repaid: float = 0.0


@dataclass
class LotAudit:
    lot: Lot
    verdict: str = "OK"  # OK | WATCH | CRITICAL
    flags: list[str] = field(default_factory=list)
    sacks_out: int = 0
    sacks_remaining: int | None = None
    kg_in: float | None = None
    rent_total: float | None = None
    rent_due: float | None = None
    loan_due: float | None = None
    dues_to_collect: float | None = None  # rent due + loan due
    cash_per_remaining_sack: float | None = None
    remaining_value_at_gate: float | None = None
    net_if_collect_and_sell: float | None = None  # gate value - dues
    sold_revenue: float = 0.0
    total_cost: float | None = None
    break_even_per_sack: float | None = None
    profit_if_sold_at_gate: float | None = None
    days_to_deadline: int | None = None
    shrinkage_pct: float | None = None

    def to_dict(self) -> dict:
        lot = self.lot
        return {
            "lot_id": lot.lot_id,
            "receipt_no": lot.receipt_no,
            "owner_name": lot.owner_name,
            "phone_masked": mask_phone(lot.phone),
            "store_name": lot.store_name,
            "chamber": lot.chamber,
            "variety": lot.variety,
            "purpose": lot.purpose,
            "verdict": self.verdict,
            "flags": self.flags,
            "sacks_in": lot.sacks_in,
            "sacks_out": self.sacks_out,
            "sacks_damaged": lot.sacks_damaged,
            "sacks_remaining": self.sacks_remaining,
            "kg_in": _round(self.kg_in),
            "rent_total_tk": _round(self.rent_total),
            "rent_due_tk": _round(self.rent_due),
            "loan_due_tk": _round(self.loan_due),
            "dues_to_collect_tk": _round(self.dues_to_collect),
            "cash_per_remaining_sack_tk": _round(self.cash_per_remaining_sack),
            "gate_price_per_sack_tk": lot.gate_price_per_sack,
            "remaining_value_at_gate_tk": _round(self.remaining_value_at_gate),
            "net_if_collect_and_sell_tk": _round(self.net_if_collect_and_sell),
            "sold_revenue_tk": _round(self.sold_revenue),
            "total_cost_tk": _round(self.total_cost),
            "break_even_per_sack_tk": _round(self.break_even_per_sack),
            "profit_if_sold_at_gate_tk": _round(self.profit_if_sold_at_gate),
            "withdrawal_deadline": (
                lot.withdrawal_deadline.isoformat() if lot.withdrawal_deadline else None
            ),
            "days_to_deadline": self.days_to_deadline,
            "shrinkage_pct": _round(self.shrinkage_pct),
        }


def _round(value: float | None) -> float | None:
    return None if value is None else round(value, 2)


def load_lots(path: str | Path) -> list[Lot]:
    lots: list[Lot] = []
    with open(path, newline="", encoding="utf-8-sig") as handle:
        for row in csv.DictReader(handle):
            if not (row.get("lot_id") or "").strip():
                continue
            lots.append(
                Lot(
                    lot_id=row["lot_id"].strip(),
                    receipt_no=(row.get("receipt_no") or "").strip(),
                    owner_name=(row.get("owner_name") or "").strip(),
                    phone=(row.get("phone") or "").strip(),
                    store_name=(row.get("store_name") or "").strip(),
                    chamber=(row.get("chamber") or "").strip(),
                    variety=(row.get("variety") or "").strip(),
                    purpose=(row.get("purpose") or "food").strip().lower() or "food",
                    stored_date=_date(row.get("stored_date")),
                    sacks_in=_int(row.get("sacks_in")),
                    kg_per_sack=_num(row.get("kg_per_sack")),
                    cost_per_sack=_num(row.get("cost_per_sack")),
                    rent_per_kg=_num(row.get("rent_per_kg")),
                    rent_paid=_num(row.get("rent_paid")) or 0.0,
                    loan_taken=_num(row.get("loan_taken")) or 0.0,
                    loan_interest_pct=_num(row.get("loan_interest_pct")) or 0.0,
                    loan_repaid=_num(row.get("loan_repaid")) or 0.0,
                    withdrawal_deadline=_date(row.get("withdrawal_deadline")),
                    sacks_damaged=_int(row.get("sacks_damaged")) or 0,
                    gate_price_per_sack=_num(row.get("gate_price_per_sack")),
                )
            )
    return lots


def load_withdrawals(path: str | Path) -> list[Withdrawal]:
    rows: list[Withdrawal] = []
    with open(path, newline="", encoding="utf-8-sig") as handle:
        for row in csv.DictReader(handle):
            if not (row.get("lot_id") or "").strip():
                continue
            rows.append(
                Withdrawal(
                    lot_id=row["lot_id"].strip(),
                    date=_date(row.get("date")),
                    sacks_out=_int(row.get("sacks_out")) or 0,
                    kg_out=_num(row.get("kg_out")),
                    sale_price_per_sack=_num(row.get("sale_price_per_sack")),
                    rent_paid=_num(row.get("rent_paid")) or 0.0,
                    loan_repaid=_num(row.get("loan_repaid")) or 0.0,
                )
            )
    return rows


CRITICAL_FLAGS = {
    "UNDERWATER",
    "OVERDUE_WITHDRAWAL",
    "MORE_OUT_THAN_IN",
    "DUPLICATE_RECEIPT",
    "DUPLICATE_LOT_ID",
    "WITHDRAWAL_UNKNOWN_LOT",
}


def audit(
    lots: list[Lot],
    withdrawals: list[Withdrawal],
    *,
    as_of: date,
    rent_ceiling_per_kg: float | None = None,
    due_soon_days: int = 30,
    shrinkage_warn_pct: float = 5.0,
) -> tuple[list[LotAudit], list[str]]:
    """Audit every lot. Returns (audits, file-level problems)."""
    problems: list[str] = []
    by_lot: dict[str, list[Withdrawal]] = {}
    known = {lot.lot_id for lot in lots}
    for withdrawal in withdrawals:
        if withdrawal.lot_id not in known:
            problems.append(f"WITHDRAWAL_UNKNOWN_LOT:{withdrawal.lot_id}")
            continue
        by_lot.setdefault(withdrawal.lot_id, []).append(withdrawal)

    receipt_counts: dict[str, int] = {}
    id_counts: dict[str, int] = {}
    for lot in lots:
        id_counts[lot.lot_id] = id_counts.get(lot.lot_id, 0) + 1
        if lot.receipt_no:
            key = (lot.store_name.lower(), lot.receipt_no)
            receipt_counts[key] = receipt_counts.get(key, 0) + 1

    audits: list[LotAudit] = []
    for lot in lots:
        result = LotAudit(lot=lot)
        flags = result.flags
        rows = by_lot.get(lot.lot_id, [])

        if id_counts[lot.lot_id] > 1:
            flags.append("DUPLICATE_LOT_ID")
        if lot.receipt_no and receipt_counts.get((lot.store_name.lower(), lot.receipt_no), 0) > 1:
            flags.append("DUPLICATE_RECEIPT")
        if not lot.receipt_no:
            flags.append("MISSING_RECEIPT_NO")
        if lot.sacks_in is None or lot.kg_per_sack is None:
            flags.append("MISSING_SACKS_OR_WEIGHT")
        if lot.rent_per_kg is None:
            flags.append("MISSING_RENT_RATE")
        if lot.withdrawal_deadline is None:
            flags.append("MISSING_DEADLINE")
        if rent_ceiling_per_kg is not None and lot.rent_per_kg is not None:
            if lot.rent_per_kg > rent_ceiling_per_kg:
                flags.append("RENT_ABOVE_CEILING")

        result.sacks_out = sum(r.sacks_out for r in rows)
        result.sold_revenue = sum(
            r.sacks_out * r.sale_price_per_sack
            for r in rows
            if r.sale_price_per_sack is not None
        )
        if any(r.sacks_out and r.sale_price_per_sack is None for r in rows):
            flags.append("SALE_PRICE_MISSING")
        if lot.stored_date and any(r.date and r.date < lot.stored_date for r in rows):
            flags.append("WITHDRAWAL_BEFORE_STORED")

        if lot.sacks_in is not None:
            result.sacks_remaining = lot.sacks_in - result.sacks_out - lot.sacks_damaged
            if result.sacks_remaining < 0:
                flags.append("MORE_OUT_THAN_IN")
            if lot.kg_per_sack is not None:
                result.kg_in = lot.sacks_in * lot.kg_per_sack

        # Season rent is charged on the weight that went in, even when
        # sacks leave early -- that is how the receipt (bond) is written.
        if result.kg_in is not None and lot.rent_per_kg is not None:
            result.rent_total = result.kg_in * lot.rent_per_kg
            rent_paid = lot.rent_paid + sum(r.rent_paid for r in rows)
            result.rent_due = max(result.rent_total - rent_paid, 0.0)
            if rent_paid > result.rent_total + 0.01:
                flags.append("RENT_OVERPAID")

        loan_total = lot.loan_taken * (1 + lot.loan_interest_pct / 100.0)
        loan_repaid = lot.loan_repaid + sum(r.loan_repaid for r in rows)
        result.loan_due = max(loan_total - loan_repaid, 0.0)
        if loan_repaid > loan_total + 0.01:
            flags.append("LOAN_OVERPAID")

        if result.rent_due is not None:
            result.dues_to_collect = result.rent_due + result.loan_due

        remaining = result.sacks_remaining
        if remaining is not None and remaining > 0 and result.dues_to_collect is not None:
            result.cash_per_remaining_sack = result.dues_to_collect / remaining
        if remaining is not None and remaining > 0 and lot.gate_price_per_sack is not None:
            result.remaining_value_at_gate = remaining * lot.gate_price_per_sack
            if result.dues_to_collect is not None:
                result.net_if_collect_and_sell = (
                    result.remaining_value_at_gate - result.dues_to_collect
                )
                if result.net_if_collect_and_sell < 0:
                    flags.append("UNDERWATER")
                elif result.dues_to_collect > 0 and (
                    result.net_if_collect_and_sell < 0.1 * result.remaining_value_at_gate
                ):
                    flags.append("THIN_MARGIN_OVER_DUES")
        if remaining is not None and remaining > 0 and lot.gate_price_per_sack is None:
            flags.append("GATE_PRICE_MISSING")

        if (
            lot.sacks_in is not None
            and lot.cost_per_sack is not None
            and result.rent_total is not None
        ):
            interest = lot.loan_taken * lot.loan_interest_pct / 100.0
            result.total_cost = lot.sacks_in * lot.cost_per_sack + result.rent_total + interest
            saleable = lot.sacks_in - lot.sacks_damaged
            if saleable > 0:
                result.break_even_per_sack = result.total_cost / saleable
            if result.remaining_value_at_gate is not None:
                result.profit_if_sold_at_gate = (
                    result.sold_revenue + result.remaining_value_at_gate - result.total_cost
                )
                if result.profit_if_sold_at_gate < 0:
                    flags.append("LOSS_AT_GATE_PRICE")

        if lot.withdrawal_deadline is not None:
            result.days_to_deadline = (lot.withdrawal_deadline - as_of).days
            if remaining is not None and remaining > 0:
                if result.days_to_deadline < 0:
                    flags.append("OVERDUE_WITHDRAWAL")
                elif result.days_to_deadline <= due_soon_days:
                    flags.append("DEADLINE_DUE_SOON")

        kg_out_rows = [r for r in rows if r.kg_out is not None and r.sacks_out]
        if kg_out_rows and lot.kg_per_sack:
            expected = sum(r.sacks_out for r in kg_out_rows) * lot.kg_per_sack
            actual = sum(r.kg_out or 0.0 for r in kg_out_rows)
            if expected > 0:
                result.shrinkage_pct = (expected - actual) / expected * 100.0
                if result.shrinkage_pct > shrinkage_warn_pct:
                    flags.append("HIGH_SHRINKAGE")

        if any(flag in CRITICAL_FLAGS for flag in flags):
            result.verdict = "CRITICAL"
        elif flags:
            result.verdict = "WATCH"
        audits.append(result)
    return audits, problems


def summarise(audits: list[LotAudit]) -> dict:
    def total(attr: str) -> float:
        return round(sum(getattr(a, attr) or 0.0 for a in audits), 2)

    by_store: dict[str, dict] = {}
    by_owner: dict[str, dict] = {}
    for a in audits:
        store = by_store.setdefault(
            a.lot.store_name or "(unknown store)",
            {"lots": 0, "sacks_remaining": 0, "dues_tk": 0.0, "underwater_lots": 0},
        )
        store["lots"] += 1
        store["sacks_remaining"] += max(a.sacks_remaining or 0, 0)
        store["dues_tk"] = round(store["dues_tk"] + (a.dues_to_collect or 0.0), 2)
        store["underwater_lots"] += 1 if "UNDERWATER" in a.flags else 0
        owner = by_owner.setdefault(
            a.lot.owner_name or "(unknown owner)",
            {"lots": 0, "sacks_remaining": 0, "dues_tk": 0.0, "phone_masked": mask_phone(a.lot.phone)},
        )
        owner["lots"] += 1
        owner["sacks_remaining"] += max(a.sacks_remaining or 0, 0)
        owner["dues_tk"] = round(owner["dues_tk"] + (a.dues_to_collect or 0.0), 2)
    return {
        "lots": len(audits),
        "critical": sum(1 for a in audits if a.verdict == "CRITICAL"),
        "watch": sum(1 for a in audits if a.verdict == "WATCH"),
        "ok": sum(1 for a in audits if a.verdict == "OK"),
        "sacks_remaining": sum(max(a.sacks_remaining or 0, 0) for a in audits),
        "rent_due_tk": total("rent_due"),
        "loan_due_tk": total("loan_due"),
        "dues_to_collect_tk": total("dues_to_collect"),
        "remaining_value_at_gate_tk": total("remaining_value_at_gate"),
        "by_store": by_store,
        "by_owner": by_owner,
    }
