# User Stories: AP Reconciliation Platform

Stories are written from the point of view of the people who would use the system. Each acceptance criterion is a pass/fail check and uses the real values in `src/reconcile.py`. The data is synthetic, and the stories were written from the project's features, not by a client.

**Format:** As a [user], I want [capability], so that [benefit].

---

### US-01: Exact matching
As an **AP clerk**, I want invoices matched to payments automatically using the invoice reference, so that I don't compare them by hand.
- A payment whose parsed reference matches an invoice is matched to it.
- If the amounts differ by 0.5% or less, the status is `matched_clean`.
- If they differ by more than 0.5%, the status is `matched_amount_mismatch`.

### US-02: Fuzzy matching for missing or garbled references
As an **AP clerk**, I want items with no usable reference matched on vendor name, amount and date, so that typos and bad bank references don't create false exceptions.
- A candidate needs vendor similarity of at least 70 (0-100 scale) and an amount within 10%.
- The combined confidence (60% vendor, 40% amount) must be at least 0.55 to accept the match.
- Accepted matches get the status `matched_fuzzy`.

### US-03: Duplicate payments
As an **AP manager**, I want duplicate payments flagged, so that the company does not pay the same invoice twice.
- A second payment against an already paid invoice is given a duplicate status (`matched_duplicate`, or `matched_duplicate+date_anomaly`).
- Duplicates appear in the exceptions export.

### US-04: Date anomalies
As a **finance controller**, I want payments with unusual timing flagged, so that early, late or inconsistent payments are reviewed.
- Records with a date problem are given the status `date_anomaly`.
- The payment date lag is available as a field in the export.

### US-05: Unmatched invoices and orphan payments
As an **AP manager**, I want invoices with no payment and payments with no invoice listed separately, so that I can chase them.
- Invoices with no payment are `unmatched_invoice`; payments with no invoice are `unmatched_payment`.
- Orphan payment detection on the test data is 90% (36 of 40).

### US-06: Data validation before matching
As an **analyst**, I want bad input rows caught and reported before reconciliation, so that results are not built on broken data.
- Rows with a missing or non-positive amount are flagged.
- Rows with a currency other than GBP, USD or EUR are flagged.
- A quality report (`ingestion_quality_report.json`) lists issue counts and the affected row IDs.
- Bad rows are quarantined and reported, never silently dropped or matched.

### US-07: Machine-learning anomaly scoring
As a **finance controller**, I want records scored for how unusual they are, so that problems beyond fixed rules get reviewed.
- Isolation Forest (no labels) and Random Forest (labelled) are both run.
- Precision, recall, F1 and ROC-AUC are reported for each.
- The documentation states the limitations of each model.

### US-08: Reporting and dashboard
As an **AP manager**, I want a summary and a dashboard of results, so that I can prioritise the biggest exposures.
- The report includes status distribution, financial exposure, monthly trend and top vendors.
- `master_reconciliation_export.csv` is a flat file that Power BI Desktop can read directly.
- Exposure is stated with the exchange rates used.

### US-09: Traceability for audit
As an **auditor**, I want every record to have one clear status and trace back to its source, so that any result can be verified.
- Every invoice and payment ends in exactly one status.
- Results can be compared with the ground-truth file the data generator creates.

### US-10: Repeatable and tested
As a **maintainer**, I want the whole pipeline to run with one command and be tested, so that changes don't silently break results.
- `python3 run_pipeline.py` runs all five stages in order.
- The run stops with a clear message if any stage fails.
- `pytest tests/ -v` runs unit tests on the matching and validation logic.
