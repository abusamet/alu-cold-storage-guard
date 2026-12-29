# SPDX-License-Identifier: MIT
"""Text / JSON / CSV rendering and owner message drafts (EN + Bangla)."""

from __future__ import annotations

import csv
import io
import json

from .core import LotAudit, mask_phone, summarise

LABELS = {
    "en": {"title": "Potato cold-storage lot audit", "verdict": "verdict",
           "remaining": "sacks left", "dues": "dues to collect Tk",
           "gate": "gate Tk/sack", "net": "net if collect+sell Tk",
           "breakeven": "break-even Tk/sack", "flags": "flags", "none": "none"},
    "bn": {"title": "আলু কোল্ড স্টোরেজ লট অডিট", "verdict": "অবস্থা",
           "remaining": "বাকি বস্তা", "dues": "তুলতে বকেয়া টাকা",
           "gate": "গেট দর টাকা/বস্তা", "net": "তুলে বিক্রিতে নিট টাকা",
           "breakeven": "ব্রেক-ইভেন টাকা/বস্তা", "flags": "সতর্কতা", "none": "নেই"},
}


def _fmt(value: float | int | None) -> str:
    if value is None:
        return "-"
    if isinstance(value, float):
        return f"{value:,.2f}"
    return str(value)


def render_text(audits: list[LotAudit], problems: list[str], lang: str = "en") -> str:
    label = LABELS.get(lang, LABELS["en"])
    lines = [label["title"]]
    for a in audits:
        lines.append(
            f"{a.lot.lot_id} ({a.lot.store_name or '-'}, receipt {a.lot.receipt_no or '-'}) "
            f"{label['verdict']}={a.verdict} {label['remaining']}={_fmt(a.sacks_remaining)} "
            f"{label['dues']}={_fmt(a.dues_to_collect)} "
            f"{label['gate']}={_fmt(a.lot.gate_price_per_sack)} "
            f"{label['net']}={_fmt(a.net_if_collect_and_sell)} "
            f"{label['breakeven']}={_fmt(a.break_even_per_sack)} "
            f"{label['flags']}={','.join(a.flags) if a.flags else label['none']}"
        )
    summary = summarise(audits)
    lines.append(
        f"Summary: lots={summary['lots']} critical={summary['critical']} "
        f"watch={summary['watch']} ok={summary['ok']} "
        f"sacks_remaining={summary['sacks_remaining']} "
        f"dues_tk={summary['dues_to_collect_tk']:,.2f}"
    )
    for problem in problems:
        lines.append(f"Problem: {problem}")
    return "\n".join(lines) + "\n"


def render_json(audits: list[LotAudit], problems: list[str]) -> str:
    payload = {
        "lots": [a.to_dict() for a in audits],
        "summary": summarise(audits),
        "problems": problems,
        "drafts": [draft_for(a) for a in audits if a.verdict != "OK"],
    }
    return json.dumps(payload, ensure_ascii=False, indent=2) + "\n"


def render_csv(audits: list[LotAudit]) -> str:
    buffer = io.StringIO()
    rows = [a.to_dict() for a in audits]
    if not rows:
        return ""
    writer = csv.DictWriter(buffer, fieldnames=list(rows[0].keys()))
    writer.writeheader()
    for row in rows:
        row = dict(row)
        row["flags"] = ";".join(row["flags"])
        writer.writerow(row)
    return buffer.getvalue()


def draft_for(a: LotAudit) -> dict:
    """A ready-to-send reminder draft. Draft only -- nothing is sent."""
    lot = a.lot
    deadline = lot.withdrawal_deadline.isoformat() if lot.withdrawal_deadline else "-"
    en = (
        f"Assalamu alaikum {lot.owner_name or 'bhai'}, your potato lot {lot.lot_id} "
        f"(receipt {lot.receipt_no or '-'}) at {lot.store_name or 'the cold store'} has "
        f"{a.sacks_remaining if a.sacks_remaining is not None else '-'} sacks remaining. "
        f"Rent and loan dues before collection: Tk {a.dues_to_collect:,.0f}. "
        f"Withdrawal deadline: {deadline}. Please confirm your collection plan."
        if a.dues_to_collect is not None
        else f"Assalamu alaikum {lot.owner_name or 'bhai'}, please confirm the rent "
        f"rate and deadline for potato lot {lot.lot_id} so the dues can be calculated."
    )
    bn = (
        f"আসসালামু আলাইকুম {lot.owner_name or ''}, {lot.store_name or 'কোল্ড স্টোরেজে'} "
        f"আপনার আলুর লট {lot.lot_id} (রসিদ {lot.receipt_no or '-'})-এ "
        f"{a.sacks_remaining if a.sacks_remaining is not None else '-'} বস্তা বাকি আছে। "
        f"তোলার আগে ভাড়া ও ঋণ বকেয়া: {a.dues_to_collect:,.0f} টাকা। "
        f"তোলার শেষ তারিখ: {deadline}। অনুগ্রহ করে তোলার পরিকল্পনা জানাবেন।"
        if a.dues_to_collect is not None
        else f"আসসালামু আলাইকুম {lot.owner_name or ''}, লট {lot.lot_id}-এর ভাড়ার হার ও "
        f"শেষ তারিখ জানালে বকেয়া হিসাব করা যাবে।"
    )
    return {"lot_id": lot.lot_id, "phone_masked": mask_phone(lot.phone), "en": en, "bn": bn}
