# Requirements Traceability Matrix: AP Reconciliation Platform

This matrix links each business requirement (`01-business-requirements.md`) to the user stories that cover it (`02-user-stories.md`), the code that implements it, and the evidence that it works. It also shows where evidence is missing, so the gaps are visible and not hidden.

**Evidence types**
- **Unit test:** an automated pytest test in `tests/test_pipeline.py` (21 tests in total).
- **UAT case:** a case in `07-uat-script.md`, run with `python3 tests/run_uat.py`.
- **Run output:** a result from running `python3 run_pipeline.py` and comparing with `data/ground_truth.csv` or the generated reports.
- **Not yet tested:** implemented, but no automated test or measured result exists.

## 1. Requirements to evidence

| Req | Business requirement | User stories | Implemented in | Evidence | Coverage |
|---|---|---|---|---|---|
| BR-1 | Validate data before matching; quarantine and report bad rows | US-06 | `src/ingest.py` | Unit tests: vendor-name normalisation (3), `test_ingest_flags_zero_amount_and_bad_currency_on_invoices`, `test_ingest_flags_bad_payment_rows`; UAT-08; `ingestion_quality_report.json` | **Partial:** detection and reporting are tested; quarantine is not implemented (see section 4) |
| BR-2 | Match on the parsed invoice reference | US-01 | `src/reconcile.py` (Stage 1) | `test_reconcile_exact_match`; 5 amount-difference tests; UAT-01, UAT-03 | **Covered** |
| BR-3 | Fuzzy match on vendor, amount and date with documented thresholds | US-02 | `src/reconcile.py` (Stage 2) | `test_reconcile_recovers_unreferenced_payment_via_fuzzy`; 4 threshold-boundary tests (confidence floor above and below, vendor floor, 10% amount window); UAT-02, UAT-07 | **Covered** |
| BR-4 | Every record gets exactly one status | US-09 | `src/reconcile.py` | Run output: 97.6% accuracy against ground truth (README figure) | **Run output only** |
| BR-5 | Flag amount mismatches, duplicates, date anomalies, unmatched invoices and orphan payments | US-03, US-04, US-05 | `src/reconcile.py` | 3 date-status tests; `test_reconcile_flags_duplicate_payment`; `test_reconcile_flags_true_orphan`; UAT-03 to UAT-06; run output: orphan detection 36 of 40 | **Covered** |
| BR-6 | ML anomaly scoring with reported performance | US-07 | `src/ml_anomaly.py` | Run output: precision, recall, F1, ROC-AUC for both models (README) | **Run output only** |
| BR-7 | Summary, charts and a Power BI export | US-08 | `src/report.py` | Run output: `SUMMARY.md`, four charts, `master_reconciliation_export.csv`, `summary_report.json` | **Run output only** |
| BR-8 | One-command run and automated tests | US-10 | `run_pipeline.py`, `tests/` | 21 pytest tests; pipeline stops if a stage fails | **Covered** |

## 2. User stories to requirements

| Story | Title | Requirement |
|---|---|---|
| US-01 | Exact matching | BR-2 |
| US-02 | Fuzzy matching | BR-3 |
| US-03 | Duplicate payments | BR-5 |
| US-04 | Date anomalies | BR-5 |
| US-05 | Unmatched invoices and orphan payments | BR-5 |
| US-06 | Data validation before matching | BR-1 |
| US-07 | Machine-learning anomaly scoring | BR-6 |
| US-08 | Reporting and dashboard | BR-7 |
| US-09 | Traceability for audit | BR-4 |
| US-10 | Repeatable and tested | BR-8 |

Every requirement has at least one story, and every story maps to a requirement.

## 3. Gaps closed

These four gaps were found when the matrix was first written and are now closed by tests in `tests/test_pipeline.py`.

| Gap | Test added |
|---|---|
| Duplicate-payment status untested | `test_reconcile_flags_duplicate_payment` |
| Amount-mismatch status untested | `test_amount_one_percent_off_is_mismatch`, `test_amount_point_three_percent_off_is_clean` |
| Ingestion checks untested | `test_ingest_flags_zero_amount_and_bad_currency_on_invoices`, `test_ingest_flags_bad_payment_rows` |
| Fuzzy thresholds untested at the boundary | `test_fuzzy_pair_just_below_confidence_floor_stays_unmatched`, `test_fuzzy_pair_just_above_confidence_floor_is_matched`, `test_fuzzy_rejects_vendor_below_similarity_floor`, `test_fuzzy_rejects_amount_outside_ten_percent_window` |

## 4. Gaps still open

| Gap | Risk | Planned fix |
|---|---|---|
| BR-1 says bad rows are quarantined, but `ingest.py` only flags them. Flagged rows still go into matching (for example an invoice with amount 0 would be matched). | The requirement says one thing and the code does another; a bad row could produce a misleading status | Exclude flagged rows from `reconcile()` and list them in a quarantine file (Release 2, Must) |
| BR-4, BR-6 and BR-7 rest on run output, not automated tests | A regression in accuracy or the export would only show on a manual run | Add an evaluation step that fails if accuracy or the export columns change (Release 2, Should) |
| The calculation behind the 97.6% accuracy figure is not in the repository | The number cannot be reproduced by someone else | Add the scoring script to the repo with its definition written down (Release 2, Should) |
