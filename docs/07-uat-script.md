# UAT Test Script: AP Reconciliation Platform

User acceptance testing checks that the system gives the result a business user expects for a given input. Each case below ties to a user story in `02-user-stories.md`.

**How the results were produced:** the inputs were run through the real `reconcile()` and `load_and_clean_invoices()` code by `tests/run_uat.py`, and the "Actual" column is the output of that run. To repeat the test:

```
python3 tests/run_uat.py
```

**Run date:** 19 December 2026  
**Environment:** Python 3.12, pandas, RapidFuzz (see `requirements.txt`)  
**Overall result:** 9 of 9 passed

## Test cases

| ID | Story | Input | Expected | Actual | Result |
|---|---|---|---|---|---|
| UAT-01 | US-01 | Invoice INV-1 £1,000 Acme; payment £1,000 Acme quoting INV-1, 9 days later | matched_clean | matched_clean | PASS |
| UAT-02 | US-02 | Invoice £1,000 'Northwind Traders'; payment £1,000 'Northwind Trading' with no invoice reference | matched_fuzzy | matched_fuzzy | PASS |
| UAT-03 | US-01 | Invoice £1,000; payment £1,010 (1% over) quoting the invoice | matched_amount_mismatch | matched_amount_mismatch | PASS |
| UAT-04 | US-03 | Invoice £1,000; two payments of £1,000 both quoting the invoice | matched_duplicate, matched_duplicate | matched_duplicate, matched_duplicate | PASS |
| UAT-05 | US-05 | Invoice £1,000 Acme with no payment; payment £9,999 'Totally Unrelated Inc' for a non-existent invoice | unmatched_invoice, unmatched_payment | unmatched_invoice, unmatched_payment | PASS |
| UAT-06 | US-04 | Invoice dated 20 Jan; payment £1,000 dated 1 Jan (before the invoice), quoting the invoice | date_anomaly | date_anomaly | PASS |
| UAT-07 | US-02 | Invoice £1,000 'acme'; payment £1,080 'acne' (vendor similarity 75, 8% off) with no reference | unmatched_invoice, unmatched_payment | unmatched_invoice, unmatched_payment | PASS |
| UAT-08 | US-06 | Invoice file with INV-1 amount 0, INV-2 currency 'XYZ', INV-3 valid | invalid_amount:INV-1, invalid_currency:INV-2 | invalid_amount:INV-1, invalid_currency:INV-2 | PASS |
| UAT-09 | US-06 | Invoice INV-1 with amount 0 (and valid INV-3 for another vendor); payment TXN-1 quotes INV-1 | -:unmatched_invoice, TXN-1:unmatched_payment, quarantined:INV-1 | -:unmatched_invoice, TXN-1:unmatched_payment, quarantined:INV-1 | PASS |

## Notes on the cases

- **UAT-02** and **UAT-07** test the same feature from both sides: a garbled vendor name with a good amount is recovered, and the same kind of pair with an amount 8% off is rejected because its combined confidence (0.53) is below the 0.55 floor.
- **UAT-04** returns two rows because both payments are flagged, not only the second one.
- **UAT-05** checks both leftovers at once: an unpaid invoice and an orphan payment.
- **UAT-08** tests detection and reporting.
- **UAT-09** tests what happens next: the zero-amount invoice is quarantined, so the payment that quotes it is not matched to it and appears as an orphan payment. In the Actual column, `-` means there was no payment, and `quarantined:` means the row went to `quarantined_rows.csv`.

## Full-dataset check

The same pipeline was also run on the full synthetic dataset (1,200 invoices, 1,215 payments) with `python3 run_pipeline.py`:

| Check | Expected | Actual | Result |
|---|---|---|---|
| Orphan payments found (planted in `ground_truth.csv`) | 40 of 40 | 36 of 40 | Known limit |
| Records given the status the ground truth expects | At least 95% | 97.3% (1,206 of 1,240) | Pass |
| Duplicate payments labelled as duplicates | All 74 | 59 of 74 | Known limit |
| Records needing no follow-up (pass rate) | Reported | 74.9% | Reported |
| Total flagged exposure | Reported | £3,945,605.24 across 444 records | Reported |

The 15 missed duplicates each had only one of the two payments quoting the invoice number, so the second payment was reported as an orphan payment. It is still flagged for investigation, but the label is wrong. This is in the backlog.

The four missed orphan payments were each fuzzy matched to an invoice that had no payment of its own, with a similar vendor name and an amount 4% to 8% away. The match confidence was 0.675 to 0.833, so they passed the 0.55 floor. The Hungarian-assignment item in the backlog is aimed at this kind of false match, although better thresholds may also help.
