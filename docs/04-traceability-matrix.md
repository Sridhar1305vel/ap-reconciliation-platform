# Requirements Traceability Matrix: AP Reconciliation Platform

This matrix links each business requirement (`01-business-requirements.md`) to the user stories that cover it (`02-user-stories.md`), the code that implements it, and the evidence that it works. It also shows where evidence is missing, so the gaps are visible and not hidden.

**Evidence types**
- **Unit test:** an automated pytest test in `tests/test_pipeline.py` (26 tests in total).
- **UAT case:** a case in `07-uat-script.md`, run with `python3 tests/run_uat.py`.
- **Evaluation script:** `src/evaluate.py`, run as the last pipeline stage. It scores results against `data/ground_truth.csv` and stops the pipeline if accuracy falls below 95% or an export column is missing.
- **Run output:** a result from running `python3 run_pipeline.py` and comparing with `data/ground_truth.csv` or the generated reports.
- **Not yet tested:** implemented, but no automated test or measured result exists.

## 1. Requirements to evidence

| Req | Business requirement | User stories | Implemented in | Evidence | Coverage |
|---|---|---|---|---|---|
| BR-1 | Validate data before matching; quarantine and report bad rows | US-06 | `src/ingest.py`, `src/reconcile.py` | Unit tests: vendor-name normalisation (3), 2 ingestion-check tests, 3 quarantine tests; UAT-08, UAT-09; `ingestion_quality_report.json`, `quarantined_rows.csv` | **Covered** |
| BR-2 | Match on the parsed invoice reference | US-01 | `src/reconcile.py` (Stage 1) | `test_reconcile_exact_match`; 5 amount-difference tests; UAT-01, UAT-03 | **Covered** |
| BR-3 | Fuzzy match on vendor, amount and date with documented thresholds | US-02 | `src/reconcile.py` (Stage 2) | `test_reconcile_recovers_unreferenced_payment_via_fuzzy`; 4 threshold-boundary tests (confidence floor above and below, vendor floor, 10% amount window); UAT-02, UAT-07 | **Covered** |
| BR-4 | Every record gets exactly one status | US-09 | `src/reconcile.py`, `src/evaluate.py` | `test_evaluate_scores_each_scenario_against_accepted_statuses`; evaluation run: 97.3% of 1,240 ground-truth records correct, with a 95% floor that stops the pipeline | **Covered** |
| BR-5 | Flag amount mismatches, duplicates, date anomalies, unmatched invoices and orphan payments | US-03, US-04, US-05 | `src/reconcile.py` | 3 date-status tests; `test_reconcile_flags_duplicate_payment`; `test_reconcile_flags_true_orphan`; UAT-03 to UAT-06; run output: orphan detection 36 of 40 | **Covered** |
| BR-6 | ML anomaly scoring with reported performance | US-07 | `src/ml_anomaly.py` | Run output: precision, recall, F1, ROC-AUC for both models (README) | **Run output only** |
| BR-7 | Summary, charts and a Power BI export | US-08 | `src/report.py`, `src/evaluate.py` | `test_evaluate_detects_missing_export_column`; the pipeline checks all 23 export columns on every run; run output: `SUMMARY.md`, four charts, `master_reconciliation_export.csv`, `summary_report.json` | **Covered** for the export columns; charts and summary are run output only |
| BR-8 | One-command run and automated tests | US-10 | `run_pipeline.py`, `tests/` | 26 pytest tests; CI runs them on every push; pipeline stops if a stage fails | **Covered** |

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

Found when the matrix was first written, and now closed by tests and code.

| Gap | Closed by |
|---|---|
| Duplicate-payment status untested | `test_reconcile_flags_duplicate_payment` |
| Amount-mismatch status untested | `test_amount_one_percent_off_is_mismatch`, `test_amount_point_three_percent_off_is_clean` |
| Ingestion checks untested | `test_ingest_flags_zero_amount_and_bad_currency_on_invoices`, `test_ingest_flags_bad_payment_rows` |
| Fuzzy thresholds untested at the boundary | 4 tests: confidence floor above and below, vendor floor, 10% amount window |
| BR-1 promised quarantine but the code only flagged bad rows | `split_quarantine` in `ingest.py`; `reconcile.run()` now leaves those rows out of matching and writes `quarantined_rows.csv`; 3 unit tests and UAT-09 |
| The 97.6% accuracy figure could not be reproduced | `src/evaluate.py` with the scoring rule written at the top. Its result is 97.3%, so the README figure was corrected. |
| No automated guard on accuracy or on the export | `evaluate.py` fails the pipeline if accuracy is under 95% or an export column is missing |

## 4. Gaps still open

| Gap | Risk | Planned fix |
|---|---|---|
| BR-6 (ML metrics) rests on run output, not an automated test | A regression in model quality would only show on a manual run | Add a metric floor to the evaluation stage (backlog, Could) |
| A duplicate payment is missed as a duplicate when only one of the two payments quotes the invoice number. In the synthetic data this affects 15 of 74 planted duplicates; the unreferenced payment is shown as `unmatched_payment`, so it is still flagged, but with the wrong label. | Mislabelled exceptions could be investigated as orphan payments | Let the fuzzy stage compare unreferenced payments against already-matched invoices (Release 2, Should) |
| Charts and `SUMMARY.md` are not checked automatically | Layout or wording could break unnoticed | Low risk; check by eye on each release |
