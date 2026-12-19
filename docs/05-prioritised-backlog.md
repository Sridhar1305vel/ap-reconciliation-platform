# Prioritised Backlog (MoSCoW): AP Reconciliation Platform

Priorities use MoSCoW: **Must** (needed for the release to be useful), **Should** (important but the release works without it), **Could** (nice to have if time allows), **Won't** (agreed not to do in this release).

**How I prioritised:** by the business risk if the item is missing (wrong or hidden payments, audit failure), then by effort, and by whether another item depends on it.

## Release 1: delivered

| ID | Item | Priority | Reasoning |
|---|---|---|---|
| US-06 | Data validation before matching | Must | Matching on unvalidated data gives unreliable results |
| US-01 | Exact matching on invoice reference | Must | Clears the bulk of records with no human effort |
| US-02 | Fuzzy matching for missing references | Must | Without it, garbled references create many false exceptions |
| US-05 | Unmatched invoices and orphan payments | Must | These are the items someone must chase |
| US-03 | Duplicate payment flagging | Must | Paying twice is a direct financial loss |
| US-09 | One status per record, traceable | Must | Required for audit and for trust in the results |
| US-08 | Summary, charts and Power BI export | Must | Managers cannot act on exceptions they cannot see |
| US-04 | Date anomaly flagging | Should | Useful signal, but less costly than the items above |
| US-07 | ML anomaly scoring | Should | Rules cover the core cases; ML adds ranking beyond them |
| US-10 | One-command run and unit tests | Should | Supports maintenance; the business value is indirect |

All Release 1 items are done. Known limits are in the requirements document, section 8.

**Added after the traceability review:** the four test gaps are closed, the quarantine requirement is now implemented, and the accuracy figure comes from a script in the repository. 26 tests and 9 UAT cases pass. Items marked *new* came from that review.

## Release 2: candidates

| Item | Priority | Reasoning |
|---|---|---|
| Add unit tests for duplicates, amount mismatch, ingestion checks and fuzzy-threshold boundaries | Must | **Done.** Closed the evidence gaps; see traceability matrix, section 3 |
| *New:* Quarantine rows that fail ingestion checks instead of only flagging them | Must | **Done.** Requirement BR-1 promised quarantine; bad rows are now left out of matching and listed in `quarantined_rows.csv` |
| Load a user's own invoice and payment CSVs without regenerating synthetic data | Must | The pipeline currently regenerates synthetic data each run, so it cannot be used on other data |
| *New:* Add the accuracy scoring script and an automated check on the export columns | Should | **Done.** `src/evaluate.py` makes the accuracy figure reproducible and stops the pipeline if accuracy or the export columns regress |
| *New:* Catch duplicate payments when only one payment quotes the invoice number | Should | 15 of 74 planted duplicates are shown as an orphan payment instead of a duplicate; still flagged, but the label is wrong |
| *New:* Add a metric floor for the ML models to the evaluation stage | Could | Guards BR-6; useful but the rules already cover the core cases |
| Optimal (Hungarian) assignment instead of greedy fuzzy matching | Should | Removes rare false matches on orphan payments |
| Let a reviewer mark an exception resolved, with a note | Could | Turns a report into a workflow; needs a place to store the decisions |
| Live exchange rates for exposure reporting | Could | Fixed rates are adequate for an estimate; live rates add an outside dependency |
| Feed confirmed flags back to train the supervised model | Won't (this release) | Needs real analyst review data, which a synthetic project does not have |
| Live bank feeds or ERP integration | Won't | Out of scope for the project |
| Counterfeit currency detection | Won't | A cash-handling problem, not an accounts payable one |
