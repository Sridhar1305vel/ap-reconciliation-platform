"""
Unit tests for the reconciliation pipeline's core logic.
Run with: pytest tests/ -v
"""

import os
import sys
from datetime import datetime

import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from ingest import _normalize_vendor, load_and_clean_invoices, load_and_clean_payments, split_quarantine
from reconcile import _amount_pct_diff, _date_status, reconcile


# ---------------------------------------------------------------
# Vendor normalization
# ---------------------------------------------------------------
def test_normalize_vendor_case_insensitive():
    assert _normalize_vendor("WiLLIamS And soNs") == _normalize_vendor("Williams and Sons")


def test_normalize_vendor_strips_legal_suffixes():
    assert _normalize_vendor("Acme Ltd") == _normalize_vendor("Acme")


def test_normalize_vendor_handles_nan():
    assert _normalize_vendor(float("nan")) == ""


# ---------------------------------------------------------------
# Amount comparison
# ---------------------------------------------------------------
def test_amount_pct_diff_identical():
    assert _amount_pct_diff(100.0, 100.0) == 0.0


def test_amount_pct_diff_nonzero():
    assert _amount_pct_diff(100.0, 110.0) == pytest.approx(0.10)


def test_amount_pct_diff_zero_base_nonzero_other():
    assert _amount_pct_diff(0.0, 50.0) == 1.0


# ---------------------------------------------------------------
# Date plausibility
# ---------------------------------------------------------------
def test_date_status_ok_within_window():
    status, lag = _date_status(datetime(2026, 1, 1), datetime(2026, 1, 20))
    assert status == "ok"
    assert lag == 19


def test_date_status_flags_payment_before_invoice():
    status, lag = _date_status(datetime(2026, 1, 20), datetime(2026, 1, 1))
    assert status == "date_anomaly"
    assert lag < 0


def test_date_status_flags_very_late_payment():
    status, lag = _date_status(datetime(2026, 1, 1), datetime(2026, 6, 1))
    assert status == "date_anomaly"


# ---------------------------------------------------------------
# Reconciliation engine, end to end on a tiny fixture
# ---------------------------------------------------------------
@pytest.fixture
def tiny_fixture():
    invoices = pd.DataFrame([
        {"invoice_id": "INV-1", "vendor_name": "Acme Ltd", "vendor_key": "acme",
         "invoice_date": pd.Timestamp("2026-01-01"), "due_date": pd.Timestamp("2026-01-31"),
         "amount": 1000.0, "currency": "GBP"},
        {"invoice_id": "INV-2", "vendor_name": "Beta Co", "vendor_key": "beta co",
         "invoice_date": pd.Timestamp("2026-01-05"), "due_date": pd.Timestamp("2026-02-04"),
         "amount": 500.0, "currency": "GBP"},
    ])
    payments = pd.DataFrame([
        {"transaction_id": "TXN-1", "vendor_name": "Acme Ltd", "vendor_key": "acme",
         "payment_date": pd.Timestamp("2026-01-10"), "amount": 1000.0, "currency": "GBP",
         "reference_note": "Payment for INV-1", "referenced_invoice_id": "INV-1"},
        # Beta Co payment has NO parseable reference -> must be recovered via fuzzy matching
        {"transaction_id": "TXN-2", "vendor_name": "Beta Co", "vendor_key": "beta co",
         "payment_date": pd.Timestamp("2026-01-12"), "amount": 500.0, "currency": "GBP",
         "reference_note": "BACS TRANSFER", "referenced_invoice_id": None},
    ])
    return invoices, payments


def test_reconcile_exact_match(tiny_fixture):
    invoices, payments = tiny_fixture
    results = reconcile(invoices, payments)
    row = results[results["invoice_id"] == "INV-1"].iloc[0]
    assert row["status"] == "matched_clean"
    assert row["match_method"] == "exact_reference"


def test_reconcile_recovers_unreferenced_payment_via_fuzzy(tiny_fixture):
    invoices, payments = tiny_fixture
    results = reconcile(invoices, payments)
    row = results[results["invoice_id"] == "INV-2"].iloc[0]
    assert row["transaction_id"] == "TXN-2"
    assert row["match_method"] == "fuzzy"


def test_reconcile_flags_true_orphan():
    invoices = pd.DataFrame([
        {"invoice_id": "INV-1", "vendor_name": "Acme Ltd", "vendor_key": "acme",
         "invoice_date": pd.Timestamp("2026-01-01"), "due_date": pd.Timestamp("2026-01-31"),
         "amount": 1000.0, "currency": "GBP"},
    ])
    payments = pd.DataFrame([
        {"transaction_id": "TXN-99", "vendor_name": "Totally Unrelated Inc", "vendor_key": "totally unrelated",
         "payment_date": pd.Timestamp("2026-01-10"), "amount": 9999.0, "currency": "GBP",
         "reference_note": "mystery payment", "referenced_invoice_id": None},
    ])
    results = reconcile(invoices, payments)
    orphan_row = results[results["transaction_id"] == "TXN-99"].iloc[0]
    assert orphan_row["status"] == "unmatched_payment"
    unpaid_row = results[results["invoice_id"] == "INV-1"].iloc[0]
    assert unpaid_row["status"] == "unmatched_invoice"


# ---------------------------------------------------------------
# Helpers for the added boundary / status tests
# ---------------------------------------------------------------
def _inv(inv_id="INV-1", vendor="acme", amount=1000.0, date="2026-01-01"):
    return {"invoice_id": inv_id, "vendor_name": vendor, "vendor_key": vendor,
            "invoice_date": pd.Timestamp(date), "due_date": pd.Timestamp(date) + pd.Timedelta(days=30),
            "amount": amount, "currency": "GBP"}


def _pay(txn_id="TXN-1", vendor="acme", amount=1000.0, date="2026-01-10", ref="INV-1"):
    return {"transaction_id": txn_id, "vendor_name": vendor, "vendor_key": vendor,
            "payment_date": pd.Timestamp(date), "amount": amount, "currency": "GBP",
            "reference_note": f"Payment for {ref}" if ref else "BACS TRANSFER",
            "referenced_invoice_id": ref}


# ---------------------------------------------------------------
# Duplicate payments (BR-5 / US-03)
# ---------------------------------------------------------------
def test_reconcile_flags_duplicate_payment():
    results = reconcile(
        pd.DataFrame([_inv()]),
        pd.DataFrame([_pay("TXN-1", date="2026-01-10"), _pay("TXN-2", date="2026-01-12")]),
    )
    assert len(results) == 2
    assert set(results["status"]) == {"matched_duplicate"}
    assert set(results["transaction_id"]) == {"TXN-1", "TXN-2"}


# ---------------------------------------------------------------
# Amount tolerance (BR-5 / US-01): 0.5% is the clean/mismatch boundary
# ---------------------------------------------------------------
def test_amount_one_percent_off_is_mismatch():
    results = reconcile(pd.DataFrame([_inv()]), pd.DataFrame([_pay(amount=1010.0)]))
    assert results.iloc[0]["status"] == "matched_amount_mismatch"


def test_amount_point_three_percent_off_is_clean():
    results = reconcile(pd.DataFrame([_inv()]), pd.DataFrame([_pay(amount=1003.0)]))
    assert results.iloc[0]["status"] == "matched_clean"


# ---------------------------------------------------------------
# Ingestion checks (BR-1 / US-06)
# ---------------------------------------------------------------
def test_ingest_flags_zero_amount_and_bad_currency_on_invoices(tmp_path):
    f = tmp_path / "invoices.csv"
    f.write_text(
        "invoice_id,vendor_name,invoice_date,due_date,amount,currency\n"
        "INV-1,Acme Ltd,2026-01-01,2026-01-31,0,GBP\n"
        "INV-2,Beta Co,2026-01-01,2026-01-31,500,XYZ\n"
        "INV-3,Gamma Co,2026-01-01,2026-01-31,500,GBP\n"
    )
    _, report = load_and_clean_invoices(str(f))
    assert report.flagged_row_ids["invalid_amount"] == ["INV-1"]
    assert report.flagged_row_ids["invalid_currency"] == ["INV-2"]
    assert "INV-3" not in sum(report.flagged_row_ids.values(), [])


def test_ingest_flags_bad_payment_rows(tmp_path):
    f = tmp_path / "payments.csv"
    f.write_text(
        "transaction_id,vendor_name,payment_date,amount,currency,reference_note\n"
        "TXN-1,Acme Ltd,2026-01-10,-5,GBP,Payment for INV-1\n"
        "TXN-2,Beta Co,2026-01-10,500,XYZ,Payment for INV-2\n"
        "TXN-3,Gamma Co,2026-01-10,500,GBP,BACS TRANSFER\n"
    )
    _, report = load_and_clean_payments(str(f))
    assert report.flagged_row_ids["invalid_amount"] == ["TXN-1"]
    assert report.flagged_row_ids["invalid_currency"] == ["TXN-2"]
    assert report.flagged_row_ids["unparseable_reference"] == ["TXN-3"]


# ---------------------------------------------------------------
# Fuzzy-match thresholds (BR-3 / US-02)
# "acme" vs "acne" has vendor similarity 75, so confidence = 0.45 + 0.4 * amount_score
#   8% amount gap -> 0.53 (below the 0.55 floor)   7% gap -> 0.57 (above it)
# ---------------------------------------------------------------
def test_fuzzy_pair_just_below_confidence_floor_stays_unmatched():
    results = reconcile(
        pd.DataFrame([_inv(vendor="acme")]),
        pd.DataFrame([_pay(vendor="acne", amount=1080.0, ref=None)]),
    )
    assert set(results["status"]) == {"unmatched_invoice", "unmatched_payment"}


def test_fuzzy_pair_just_above_confidence_floor_is_matched():
    results = reconcile(
        pd.DataFrame([_inv(vendor="acme")]),
        pd.DataFrame([_pay(vendor="acne", amount=1070.0, ref=None)]),
    )
    row = results[results["invoice_id"] == "INV-1"].iloc[0]
    assert row["match_method"] == "fuzzy"
    assert row["match_confidence"] >= 0.55


def test_fuzzy_rejects_vendor_below_similarity_floor():
    results = reconcile(
        pd.DataFrame([_inv(vendor="acme")]),
        pd.DataFrame([_pay(vendor="zenith", amount=1000.0, ref=None)]),
    )
    assert set(results["status"]) == {"unmatched_invoice", "unmatched_payment"}


def test_fuzzy_rejects_amount_outside_ten_percent_window():
    results = reconcile(
        pd.DataFrame([_inv(vendor="acme")]),
        pd.DataFrame([_pay(vendor="acme", amount=1110.0, ref=None)]),
    )
    assert set(results["status"]) == {"unmatched_invoice", "unmatched_payment"}


# ---------------------------------------------------------------
# Quarantine (BR-1 / US-06): bad rows must not reach matching
# ---------------------------------------------------------------
def test_quarantine_removes_blocking_rows_and_records_reason(tmp_path):
    f = tmp_path / "invoices.csv"
    f.write_text(
        "invoice_id,vendor_name,invoice_date,due_date,amount,currency\n"
        "INV-1,Acme Ltd,2026-01-01,2026-01-31,0,GBP\n"
        "INV-2,Beta Co,2026-01-01,2026-01-31,500,XYZ\n"
        "INV-3,Gamma Co,2026-01-01,2026-01-31,500,GBP\n"
    )
    df, report = load_and_clean_invoices(str(f))
    clean, bad = split_quarantine(df, report, "invoice_id")
    assert list(clean["invoice_id"]) == ["INV-3"]
    reasons = dict(zip(bad["invoice_id"], bad["quarantine_reason"]))
    assert reasons == {"INV-1": "invalid_amount", "INV-2": "invalid_currency"}


def test_quarantine_keeps_payments_with_no_invoice_reference(tmp_path):
    f = tmp_path / "payments.csv"
    f.write_text(
        "transaction_id,vendor_name,payment_date,amount,currency,reference_note\n"
        "TXN-1,Acme Ltd,2026-01-10,500,GBP,BACS TRANSFER\n"
    )
    df, report = load_and_clean_payments(str(f))
    clean, bad = split_quarantine(df, report, "transaction_id")
    assert list(clean["transaction_id"]) == ["TXN-1"]
    assert bad.empty


def test_quarantine_removes_every_copy_of_a_repeated_id(tmp_path):
    f = tmp_path / "invoices.csv"
    f.write_text(
        "invoice_id,vendor_name,invoice_date,due_date,amount,currency\n"
        "INV-1,Acme Ltd,2026-01-01,2026-01-31,100,GBP\n"
        "INV-1,Acme Ltd,2026-01-01,2026-01-31,200,GBP\n"
        "INV-2,Beta Co,2026-01-01,2026-01-31,300,GBP\n"
    )
    df, report = load_and_clean_invoices(str(f))
    clean, bad = split_quarantine(df, report, "invoice_id")
    assert list(clean["invoice_id"]) == ["INV-2"]
    assert len(bad) == 2


# ---------------------------------------------------------------
# Evaluation script (BR-4 / BR-7 evidence)
# ---------------------------------------------------------------
def test_evaluate_scores_each_scenario_against_accepted_statuses():
    from evaluate import score
    results = pd.DataFrame([
        {"invoice_id": "INV-1", "transaction_id": "TXN-1", "status": "matched_clean"},
        {"invoice_id": "INV-2", "transaction_id": "TXN-2", "status": "matched_duplicate"},
        {"invoice_id": "INV-2", "transaction_id": "TXN-3", "status": "matched_duplicate"},
        {"invoice_id": "INV-3", "transaction_id": "TXN-4", "status": "matched_duplicate"},
        {"invoice_id": "INV-3", "transaction_id": "TXN-5", "status": "matched_duplicate"},
        {"invoice_id": None, "transaction_id": "TXN-9", "status": "unmatched_payment"},
    ])
    truth = pd.DataFrame([
        {"invoice_id": "INV-1", "transaction_id": None, "scenario": "clean_match"},
        {"invoice_id": "INV-2", "transaction_id": None, "scenario": "duplicate_payment"},
        {"invoice_id": "INV-3", "transaction_id": None, "scenario": "clean_match"},  # wrongly shown as duplicate
        {"invoice_id": None, "transaction_id": "TXN-9", "scenario": "orphan_payment"},
        {"invoice_id": "INV-8", "transaction_id": None, "scenario": "unpaid_invoice"},  # missing from results
    ])
    scored = score(results, truth)
    assert list(scored["correct"]) == [True, True, False, True, False]


def test_evaluate_detects_missing_export_column(tmp_path):
    from evaluate import EXPECTED_EXPORT_COLUMNS, missing_export_columns
    f = tmp_path / "export.csv"
    f.write_text(",".join(c for c in EXPECTED_EXPORT_COLUMNS if c != "risk_level") + "\n")
    assert missing_export_columns(str(f)) == ["risk_level"]
