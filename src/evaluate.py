"""
Evaluation: score the reconciliation results against the planted ground truth,
and check that the Power BI export still has the columns the dashboard needs.

Scoring rule (written down so the headline figure can be reproduced):

  * There is one ground-truth record per invoice, plus one per orphan payment
    (1,240 for the default dataset).
  * An invoice record is CORRECT if it has at least one result row and EVERY
    result row for that invoice has a status in the accepted set for its scenario
    (table below). Requiring every row matters: a clean invoice wrongly shown as
    a duplicate is a miss.
  * An orphan-payment record is CORRECT if the payment's status is
    `unmatched_payment`.
  * Accuracy = correct records / all ground-truth records.

Accepted statuses per scenario:
  clean_match        matched_clean, matched_fuzzy
  vendor_typo        matched_fuzzy, matched_clean, matched_amount_mismatch
  amount_mismatch    matched_amount_mismatch
  duplicate_payment  matched_duplicate, matched_duplicate+date_anomaly
  date_anomaly       date_anomaly, matched_duplicate+date_anomaly
  unpaid_invoice     unmatched_invoice
  orphan_payment     unmatched_payment

A vendor_typo invoice can legitimately end as matched_amount_mismatch, because a
fuzzy match is accepted within 10% on amount but only called clean within 0.5%.

Guards (the script exits with an error if either fails, so the pipeline stops):
  * accuracy below ACCURACY_FLOOR
  * a column in EXPECTED_EXPORT_COLUMNS missing from the master export

The ground truth exists only for synthetic data. Without it, only the export
column check runs.

Output: reports/evaluation_report.json
"""

import json
import os
import sys

import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
REPORTS_DIR = os.path.join(BASE_DIR, "reports")

ACCURACY_FLOOR = 0.95

ACCEPTED_STATUSES = {
    "clean_match": {"matched_clean", "matched_fuzzy"},
    "vendor_typo": {"matched_fuzzy", "matched_clean", "matched_amount_mismatch"},
    "amount_mismatch": {"matched_amount_mismatch"},
    "duplicate_payment": {"matched_duplicate", "matched_duplicate+date_anomaly"},
    "date_anomaly": {"date_anomaly", "matched_duplicate+date_anomaly"},
    "unpaid_invoice": {"unmatched_invoice"},
    "orphan_payment": {"unmatched_payment"},
}

EXPECTED_EXPORT_COLUMNS = [
    "invoice_id", "transaction_id", "vendor_name", "invoice_amount", "payment_amount",
    "amount_pct_diff", "date_lag_days", "match_method", "match_confidence", "status",
    "currency", "invoice_date", "due_date", "payment_date", "is_rules_flagged",
    "isolation_forest_risk", "isolation_forest_flag", "random_forest_risk",
    "random_forest_flag", "combined_flag", "risk_level", "exposure_gbp",
    "ground_truth_anomaly_label",
]


def score(results: pd.DataFrame, truth: pd.DataFrame) -> pd.DataFrame:
    """Return one row per ground-truth record with a boolean `correct` column."""
    scored = truth.copy()
    by_invoice = results[results["invoice_id"].notna()].groupby("invoice_id")["status"].apply(set)
    by_payment = results[results["transaction_id"].notna()].groupby("transaction_id")["status"].apply(set)

    def is_correct(row):
        accepted = ACCEPTED_STATUSES[row["scenario"]]
        if row["scenario"] == "orphan_payment":
            statuses = by_payment.get(row["transaction_id"], set())
        else:
            statuses = by_invoice.get(row["invoice_id"], set())
        return bool(statuses) and statuses <= accepted

    scored["correct"] = scored.apply(is_correct, axis=1)
    return scored


def missing_export_columns(export_path: str) -> list:
    header = pd.read_csv(export_path, nrows=0).columns
    return [c for c in EXPECTED_EXPORT_COLUMNS if c not in header]


def run() -> bool:
    report = {}
    ok = True

    truth_path = os.path.join(DATA_DIR, "ground_truth.csv")
    results_path = os.path.join(REPORTS_DIR, "reconciliation_results.csv")
    export_path = os.path.join(REPORTS_DIR, "master_reconciliation_export.csv")

    if os.path.exists(truth_path):
        scored = score(pd.read_csv(results_path), pd.read_csv(truth_path))
        accuracy = float(scored["correct"].mean())
        by_scenario = scored.groupby("scenario")["correct"].agg(["sum", "count"])
        report["accuracy"] = round(accuracy, 4)
        report["records_scored"] = int(len(scored))
        report["by_scenario"] = {
            s: {"correct": int(r["sum"]), "total": int(r["count"]), "rate": round(r["sum"] / r["count"], 3)}
            for s, r in by_scenario.iterrows()
        }
        print("=== EVALUATION AGAINST GROUND TRUTH ===")
        print(f"Records scored: {len(scored)}")
        print(f"Accuracy: {accuracy:.1%}  (floor {ACCURACY_FLOOR:.0%})\n")
        print(f"{'scenario':<20}{'correct':>8}{'total':>7}{'rate':>8}")
        for s, r in report["by_scenario"].items():
            print(f"{s:<20}{r['correct']:>8}{r['total']:>7}{r['rate']:>8.1%}")
        if accuracy < ACCURACY_FLOOR:
            print(f"\nFAIL: accuracy {accuracy:.1%} is below the floor of {ACCURACY_FLOOR:.0%}.")
            ok = False
    else:
        print("No ground_truth.csv found; skipping accuracy scoring.")

    missing = missing_export_columns(export_path) if os.path.exists(export_path) else EXPECTED_EXPORT_COLUMNS
    report["export_columns_missing"] = missing
    if missing:
        print(f"\nFAIL: master export is missing columns: {missing}")
        ok = False
    else:
        print("\nExport check: all expected columns present.")

    with open(os.path.join(REPORTS_DIR, "evaluation_report.json"), "w") as f:
        json.dump(report, f, indent=2)
    return ok


if __name__ == "__main__":
    sys.exit(0 if run() else 1)
