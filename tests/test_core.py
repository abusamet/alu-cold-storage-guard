# SPDX-License-Identifier: MIT
from datetime import date
from pathlib import Path

from alu_cold_storage_guard.cli import main
from alu_cold_storage_guard.core import Lot, Withdrawal, audit, load_lots, load_withdrawals, mask_phone, summarise
from alu_cold_storage_guard.report import draft_for, render_csv, render_json, render_text

AS_OF = date(2026, 12, 28)
EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def lot(**overrides):
    base = dict(
        lot_id="L-1", receipt_no="R-1", owner_name="Example", phone="01710000001",
        store_name="Example Store", stored_date=date(2026, 3, 5), sacks_in=100,
        kg_per_sack=60.0, cost_per_sack=950.0, rent_per_kg=6.0,
        withdrawal_deadline=date(2027, 2, 15), gate_price_per_sack=1600.0,
    )
    base.update(overrides)
    return Lot(**base)


def run(lots, withdrawals=(), **kwargs):
    audits, problems = audit(list(lots), list(withdrawals), as_of=AS_OF, **kwargs)
    return audits, problems


def test_rent_charged_on_weight_in_even_after_partial_withdrawal():
    audits, _ = run([lot()], [Withdrawal("L-1", date(2026, 9, 1), 40, 2380, 1400)])
    a = audits[0]
    assert a.rent_total == 100 * 60 * 6
    assert a.sacks_remaining == 60
    assert a.rent_due == 36000


def test_underwater_when_dues_exceed_gate_value():
    audits, _ = run([lot(loan_taken=60000, loan_interest_pct=15, gate_price_per_sack=800)])
    a = audits[0]
    assert "UNDERWATER" in a.flags and a.verdict == "CRITICAL"
    assert a.dues_to_collect == 36000 + 69000
    assert a.net_if_collect_and_sell == 80000 - 105000
    assert a.cash_per_remaining_sack == 1050


def test_break_even_includes_cost_rent_and_interest():
    audits, _ = run([lot(loan_taken=100000, loan_interest_pct=10)])
    assert audits[0].total_cost == 95000 + 36000 + 10000
    assert audits[0].break_even_per_sack == 1410


def test_damaged_sacks_raise_break_even_and_reduce_remaining():
    audits, _ = run([lot(sacks_damaged=10)])
    a = audits[0]
    assert a.sacks_remaining == 90
    assert round(a.break_even_per_sack, 2) == round((95000 + 36000) / 90, 2)


def test_overdue_and_due_soon_deadlines():
    overdue, _ = run([lot(withdrawal_deadline=date(2026, 11, 15))])
    soon, _ = run([lot(withdrawal_deadline=date(2027, 1, 20))])
    empty, _ = run(
        [lot(withdrawal_deadline=date(2026, 11, 15))],
        [Withdrawal("L-1", date(2026, 10, 1), 100, 5900, 1500)],
    )
    assert "OVERDUE_WITHDRAWAL" in overdue[0].flags
    assert "DEADLINE_DUE_SOON" in soon[0].flags
    assert "OVERDUE_WITHDRAWAL" not in empty[0].flags


def test_rent_above_operator_ceiling_only_when_set():
    with_ceiling, _ = run([lot(rent_per_kg=6.75)], rent_ceiling_per_kg=6.0)
    without, _ = run([lot(rent_per_kg=6.75)])
    assert "RENT_ABOVE_CEILING" in with_ceiling[0].flags
    assert "RENT_ABOVE_CEILING" not in without[0].flags


def test_duplicate_receipt_same_store_but_not_across_stores():
    same, _ = run([lot(), lot(lot_id="L-2")])
    diff, _ = run([lot(), lot(lot_id="L-2", store_name="Other Store")])
    assert all("DUPLICATE_RECEIPT" in a.flags for a in same)
    assert all("DUPLICATE_RECEIPT" not in a.flags for a in diff)


def test_more_out_than_in_is_critical():
    audits, _ = run([lot()], [Withdrawal("L-1", date(2026, 9, 1), 120, None, 1400)])
    assert "MORE_OUT_THAN_IN" in audits[0].flags
    assert audits[0].verdict == "CRITICAL"


def test_unknown_lot_withdrawal_is_file_problem():
    _, problems = run([lot()], [Withdrawal("L-99", date(2026, 9, 1), 5)])
    assert problems == ["WITHDRAWAL_UNKNOWN_LOT:L-99"]


def test_shrinkage_flag_and_value():
    audits, _ = run([lot()], [Withdrawal("L-1", date(2026, 9, 1), 50, 2700, 1400)])
    assert audits[0].shrinkage_pct == 10.0
    assert "HIGH_SHRINKAGE" in audits[0].flags


def test_exit_payments_reduce_dues():
    audits, _ = run(
        [lot(loan_taken=50000)],
        [Withdrawal("L-1", date(2026, 9, 1), 10, 595, 1400, rent_paid=6000, loan_repaid=20000)],
    )
    assert audits[0].rent_due == 30000
    assert audits[0].loan_due == 30000


def test_overpaid_rent_and_loan_flagged_not_negative():
    audits, _ = run([lot(rent_paid=99999, loan_taken=1000, loan_repaid=5000)])
    a = audits[0]
    assert a.rent_due == 0 and a.loan_due == 0
    assert "RENT_OVERPAID" in a.flags and "LOAN_OVERPAID" in a.flags


def test_missing_fields_flagged():
    audits, _ = run([Lot(lot_id="L-9")])
    flags = audits[0].flags
    for expected in ("MISSING_RECEIPT_NO", "MISSING_SACKS_OR_WEIGHT",
                     "MISSING_RENT_RATE", "MISSING_DEADLINE"):
        assert expected in flags


def test_loss_at_gate_price_flag():
    audits, _ = run([lot(gate_price_per_sack=1000)])
    assert "LOSS_AT_GATE_PRICE" in audits[0].flags


def test_phone_masking():
    assert mask_phone("01710000001") == "017***001"
    assert mask_phone("") == ""


def test_bangla_digits_in_csv(tmp_path):
    path = tmp_path / "lots.csv"
    path.write_text(
        "lot_id,receipt_no,sacks_in,kg_per_sack,rent_per_kg,withdrawal_deadline,gate_price_per_sack\n"
        "L-1,R-1,১০০,৬০,৬,2027-02-15,১৬০০\n",
        encoding="utf-8",
    )
    lots = load_lots(path)
    assert lots[0].sacks_in == 100 and lots[0].rent_per_kg == 6.0


def test_examples_end_to_end():
    lots = load_lots(EXAMPLES / "lots.csv")
    withdrawals = load_withdrawals(EXAMPLES / "withdrawals.csv")
    audits, problems = audit(lots, withdrawals, as_of=AS_OF, rent_ceiling_per_kg=6.0)
    assert problems == []
    by_id = {a.lot.lot_id: a for a in audits}
    assert by_id["L-101"].verdict == "OK"
    assert round(by_id["L-101"].dues_to_collect, 2) == 102000
    assert by_id["L-102"].verdict == "CRITICAL"
    assert "UNDERWATER" in by_id["L-102"].flags
    assert "RENT_ABOVE_CEILING" in by_id["L-102"].flags
    assert "DEADLINE_DUE_SOON" in by_id["L-103"].flags
    summary = summarise(audits)
    assert summary["lots"] == 3 and summary["sacks_remaining"] == 280


def test_reports_and_drafts_hide_full_phone():
    audits, problems = run([lot(loan_taken=60000, gate_price_per_sack=800)])
    for rendered in (render_text(audits, problems), render_text(audits, problems, "bn"),
                     render_json(audits, problems), render_csv(audits)):
        assert "01710000001" not in rendered
    draft = draft_for(audits[0])
    assert "017***001" == draft["phone_masked"]
    assert "L-1" in draft["en"] and "L-1" in draft["bn"]


def test_cli_strict_exit_codes(capsys):
    args = ["audit", "--lots", str(EXAMPLES / "lots.csv"),
            "--withdrawals", str(EXAMPLES / "withdrawals.csv"),
            "--as-of", "2026-12-28", "--rent-ceiling-per-kg", "6"]
    assert main(args) == 0
    assert "L-102" in capsys.readouterr().out
    assert main(args + ["--strict"]) == 2
    capsys.readouterr()


def test_cli_json_format(capsys):
    assert main(["audit", "--lots", str(EXAMPLES / "lots.csv"),
                 "--as-of", "2026-12-28", "--format", "json"]) == 0
    out = capsys.readouterr().out
    assert '"summary"' in out and '"drafts"' in out
