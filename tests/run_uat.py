"""
UAT runner: feeds the inputs from docs/07-uat-script.md through the real
pipeline code and prints the actual result and PASS/FAIL for each case.

Run:  python3 tests/run_uat.py
(Not collected by pytest, because the file name does not start with test_.)
"""

import os
import sys
import tempfile

import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from ingest import load_and_clean_invoices, split_quarantine  # noqa: E402
from reconcile import reconcile  # noqa: E402


def inv(inv_id, vendor, amount, date="2026-01-01"):
    d = pd.Timestamp(date)
    return {"invoice_id": inv_id, "vendor_name": vendor, "vendor_key": vendor.lower(),
            "invoice_date": d, "due_date": d + pd.Timedelta(days=30), "amount": amount, "currency": "GBP"}


def pay(txn, vendor, amount, date, ref):
    return {"transaction_id": txn, "vendor_name": vendor, "vendor_key": vendor.lower(),
            "payment_date": pd.Timestamp(date), "amount": amount, "currency": "GBP",
            "reference_note": f"Payment for {ref}" if ref else "BACS TRANSFER",
            "referenced_invoice_id": ref}


def statuses(invoices, payments):
    res = reconcile(pd.DataFrame(invoices), pd.DataFrame(payments))
    return sorted(res["status"].tolist())


def uat_08():
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "invoices.csv")
        with open(path, "w") as f:
            f.write("invoice_id,vendor_name,invoice_date,due_date,amount,currency\n"
                    "INV-1,Acme Ltd,2026-01-01,2026-01-31,0,GBP\n"
                    "INV-2,Beta Co,2026-01-01,2026-01-31,500,XYZ\n"
                    "INV-3,Gamma Co,2026-01-01,2026-01-31,500,GBP\n")
        _, rep = load_and_clean_invoices(path)
    return sorted(f"{k}:{','.join(v)}" for k, v in rep.flagged_row_ids.items())


def uat_09():
    """An invoice with amount 0 is quarantined, so a payment quoting it is not matched to it."""
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "invoices.csv")
        with open(path, "w") as f:
            f.write("invoice_id,vendor_name,invoice_date,due_date,amount,currency\n"
                    "INV-1,Acme Ltd,2026-01-01,2026-01-31,0,GBP\n"
                    "INV-3,Gamma Co,2026-01-01,2026-01-31,500,GBP\n")
        df, rep = load_and_clean_invoices(path)
    clean, bad = split_quarantine(df, rep, "invoice_id")
    res = reconcile(clean, pd.DataFrame([pay("TXN-1", "Acme Ltd", 500.0, "2026-01-10", "INV-1")]))
    out = [f"quarantined:{i}" for i in bad["invoice_id"]]
    out += [f"{t}:{s}" for t, s in zip(res["transaction_id"].fillna("-"), res["status"])]
    return sorted(out)


CASES = [
    ("UAT-01", "US-01", "Invoice INV-1 £1,000 Acme; payment £1,000 Acme quoting INV-1, 9 days later",
     ["matched_clean"],
     lambda: statuses([inv("INV-1", "Acme", 1000.0)], [pay("TXN-1", "Acme", 1000.0, "2026-01-10", "INV-1")])),
    ("UAT-02", "US-02", "Invoice £1,000 'Northwind Traders'; payment £1,000 'Northwind Trading' with no invoice reference",
     ["matched_fuzzy"],
     lambda: statuses([inv("INV-1", "Northwind Traders", 1000.0)], [pay("TXN-1", "Northwind Trading", 1000.0, "2026-01-10", None)])),
    ("UAT-03", "US-01", "Invoice £1,000; payment £1,010 (1% over) quoting the invoice",
     ["matched_amount_mismatch"],
     lambda: statuses([inv("INV-1", "Acme", 1000.0)], [pay("TXN-1", "Acme", 1010.0, "2026-01-10", "INV-1")])),
    ("UAT-04", "US-03", "Invoice £1,000; two payments of £1,000 both quoting the invoice",
     ["matched_duplicate", "matched_duplicate"],
     lambda: statuses([inv("INV-1", "Acme", 1000.0)],
                      [pay("TXN-1", "Acme", 1000.0, "2026-01-10", "INV-1"), pay("TXN-2", "Acme", 1000.0, "2026-01-12", "INV-1")])),
    ("UAT-05", "US-05", "Invoice £1,000 Acme with no payment; payment £9,999 'Totally Unrelated Inc' for a non-existent invoice",
     ["unmatched_invoice", "unmatched_payment"],
     lambda: statuses([inv("INV-1", "Acme", 1000.0)], [pay("TXN-99", "Totally Unrelated Inc", 9999.0, "2026-01-10", None)])),
    ("UAT-06", "US-04", "Invoice dated 20 Jan; payment £1,000 dated 1 Jan (before the invoice), quoting the invoice",
     ["date_anomaly"],
     lambda: statuses([inv("INV-1", "Acme", 1000.0, "2026-01-20")], [pay("TXN-1", "Acme", 1000.0, "2026-01-01", "INV-1")])),
    ("UAT-07", "US-02", "Invoice £1,000 'acme'; payment £1,080 'acne' (vendor similarity 75, 8% off) with no reference",
     ["unmatched_invoice", "unmatched_payment"],
     lambda: statuses([inv("INV-1", "acme", 1000.0)], [pay("TXN-1", "acne", 1080.0, "2026-01-10", None)])),
    ("UAT-08", "US-06", "Invoice file with INV-1 amount 0, INV-2 currency 'XYZ', INV-3 valid",
     ["invalid_amount:INV-1", "invalid_currency:INV-2"],
     uat_08),
    ("UAT-09", "US-06", "Invoice INV-1 with amount 0 (and valid INV-3 for another vendor); payment TXN-1 quotes INV-1",
     ["-:unmatched_invoice", "TXN-1:unmatched_payment", "quarantined:INV-1"],
     uat_09),
]

if __name__ == "__main__":
    print("| ID | Story | Input | Expected | Actual | Result |")
    print("|---|---|---|---|---|---|")
    failed = 0
    for cid, story, text, expected, run in CASES:
        actual = run()
        ok = sorted(actual) == sorted(expected)
        failed += not ok
        print(f"| {cid} | {story} | {text} | {', '.join(expected)} | {', '.join(actual)} | {'PASS' if ok else 'FAIL'} |")
    print(f"\n{len(CASES) - failed} of {len(CASES)} passed")
    sys.exit(1 if failed else 0)
