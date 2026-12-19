# Data Dictionary and Business Rules: AP Reconciliation Platform

This page lists every field the pipeline reads or produces, and every rule with its value. It is for analysts who need to interpret the export and for auditors who need to check why a record got a status.

All values below were taken from the code, and the constant name is given so a reader can find it. If a value in code changes, this page must change with it. The data is synthetic (`src/generate_data.py`).

## 1. Input tables

### 1.1 `data/invoices.csv`

| Field | Type | Meaning | Example |
|---|---|---|---|
| `invoice_id` | text | Unique invoice number, format `INV-` plus digits | `INV-100000` |
| `vendor_name` | text | Vendor as named on the invoice | `Ryan PLC` |
| `invoice_date` | date | Date the invoice was issued | `2026-10-29` |
| `due_date` | date | Date payment is due | `2026-11-13` |
| `amount` | number | Invoice total in the invoice currency; must be above 0 | `674.02` |
| `currency` | text | `GBP`, `USD` or `EUR` | `GBP` |

### 1.2 `data/payments.csv`

| Field | Type | Meaning | Example |
|---|---|---|---|
| `transaction_id` | text | Unique bank or ledger transaction number, format `TXN-` plus digits | `TXN-200001` |
| `vendor_name` | text | Payee name as the bank recorded it (may contain typos) | `Ryan PLC` |
| `payment_date` | date | Date the payment was posted | `2026-11-06` |
| `amount` | number | Amount paid in the payment currency; must be above 0 | `674.02` |
| `currency` | text | `GBP`, `USD` or `EUR` | `GBP` |
| `reference_note` | text | Free-text narrative, which may or may not contain an invoice number | `Payment for INV-100000` |

### 1.3 Fields added during ingestion (`src/ingest.py`)

| Field | Table | How it is built |
|---|---|---|
| `vendor_key` | both | `vendor_name` in lower case, with the characters `.` and `,` removed, the words `ltd`, `llp`, `inc`, `plc` and `and` removed, and spaces tidied. The original `vendor_name` is kept for display. |
| `referenced_invoice_id` | payments | The first text matching `INV-` followed by digits, taken from `reference_note`. Empty if there is none. |

### 1.4 `data/ground_truth.csv` (synthetic data only)

| Field | Meaning |
|---|---|
| `invoice_id` | Invoice the planted scenario applies to (empty for orphan payments) |
| `transaction_id` | Payment, filled only for orphan payments |
| `scenario` | `clean_match`, `amount_mismatch`, `duplicate_payment`, `unpaid_invoice`, `vendor_typo`, `date_anomaly` or `orphan_payment` |

This file exists only because the data is generated. It is used to score the pipeline and to train and test the ML models, and a real deployment would not have it.

## 2. Output: `reports/reconciliation_results.csv`

One row per matched pair, per unmatched invoice, and per unmatched payment.

| Field | Meaning |
|---|---|
| `invoice_id` | Matched or unmatched invoice; empty for an orphan payment |
| `transaction_id` | Matched or unmatched payment; empty for an unpaid invoice |
| `vendor_name` | Vendor name from the invoice (from the payment for an orphan payment) |
| `invoice_amount` | Amount on the invoice |
| `payment_amount` | Amount paid |
| `amount_pct_diff` | `abs(invoice - payment) / invoice`, rounded to 4 decimals. If the invoice amount is 0 it is 1.0 when the payment is not 0. |
| `date_lag_days` | Payment date minus invoice date, in days |
| `match_method` | `exact_reference` (Stage 1), `fuzzy` (Stage 2), or empty if unmatched |
| `match_confidence` | 1.0 for exact matches, the combined score for fuzzy matches (3 decimals), 0.0 if unmatched |
| `status` | One of the statuses in section 3 |

### 2.1 `reports/quarantined_rows.csv`

| Field | Meaning |
|---|---|
| `table` | `invoices` or `payments` |
| `record_id` | The invoice or transaction number |
| `vendor_name`, `amount`, `currency` | The values as read, for review |
| `quarantine_reason` | One or more check names from section 5.2, separated by `;` |

The file is always written, with only a header row when nothing failed.

### 2.2 `reports/evaluation_report.json` (synthetic data only)

| Field | Meaning |
|---|---|
| `accuracy` | Share of ground-truth records whose status is in the accepted set for their scenario (rule at the top of `src/evaluate.py`) |
| `records_scored` | Number of ground-truth records (invoices plus orphan payments) |
| `by_scenario` | Correct, total and rate for each scenario |
| `export_columns_missing` | Expected export columns not found; empty when the export is complete |

## 3. Status values

| Status | When it is assigned | Needs follow-up? |
|---|---|---|
| `matched_clean` | Exact match, amount within 0.5%, date lag within the window | No |
| `matched_fuzzy` | Matched in Stage 2, amount within 0.5%, date lag within the window | No |
| `matched_amount_mismatch` | Matched (exact or fuzzy) and the amount differs by more than 0.5% | Yes |
| `matched_duplicate` | Two or more payments quote the same invoice; every one of them gets this status | Yes |
| `matched_duplicate+date_anomaly` | As above, and that payment's date is also outside the window | Yes |
| `date_anomaly` | Matched, but the date lag is outside the window. This status takes priority over an amount mismatch. | Yes |
| `unmatched_invoice` | No payment found for the invoice (it may simply be unpaid) | Chase |
| `unmatched_payment` | No invoice found for the payment (orphan payment) | Investigate |

Because a fuzzy match is only accepted within 10% on amount, a fuzzy match with an amount gap above 0.5% is reported as `matched_amount_mismatch` and not `matched_fuzzy`.

## 4. Output: `reports/master_reconciliation_export.csv` (Power BI source)

This file has all the fields in section 2, plus the fields below.

| Field | Meaning |
|---|---|
| `currency` | Currency of the invoice, or of the payment if there is no invoice |
| `invoice_date`, `due_date`, `payment_date` | Dates joined back from the source tables |
| `is_rules_flagged` | 1 if the status is `matched_amount_mismatch`, `matched_duplicate`, `matched_duplicate+date_anomaly`, `date_anomaly` or `unmatched_payment`; otherwise 0 |
| `isolation_forest_risk` | Isolation Forest score from 0 to 1 (higher means more unusual) |
| `isolation_forest_flag` | 1 if the Isolation Forest labels the record an outlier |
| `random_forest_risk` | Random Forest probability from 0 to 1 that the record is an anomaly |
| `random_forest_flag` | 1 if `random_forest_risk` is 0.5 or more |
| `combined_flag` | 1 if either model flags the record |
| `risk_level` | `High`, `Medium` or `Low` (rule in section 5.4) |
| `exposure_gbp` | Invoice amount (payment amount if there is no invoice, 0 if neither) multiplied by the fixed rate to GBP |
| `ground_truth_anomaly_label` | 1 if the planted scenario is an anomaly (synthetic data only) |

## 5. Business rules and thresholds

### 5.1 Reconciliation (`src/reconcile.py`)

| Rule | Value | Constant | Effect |
|---|---|---|---|
| Clean amount tolerance | 0.5% (0.005) | `AMOUNT_TOLERANCE_PCT` | At or below this, the amount is treated as rounding noise. Above it, the status is `matched_amount_mismatch`. |
| Minimum vendor similarity | 70 (scale 0 to 100) | `FUZZY_VENDOR_FLOOR` | A fuzzy pair below this is not considered. Score is RapidFuzz `token_sort_ratio` on `vendor_key`. |
| Fuzzy amount window | 10% (0.10) | `FUZZY_AMOUNT_TOLERANCE_PCT` | A fuzzy pair further apart than this is not considered. |
| Fuzzy confidence floor | 0.55 | `FUZZY_CONFIDENCE_FLOOR` | A fuzzy pair below this combined score is rejected. |
| Fuzzy currency rule | same currency | (in code) | Pairs in different currencies are never fuzzy matched. |
| Earliest plausible payment | 0 days after invoice | `DATE_MIN_LAG_DAYS` | A payment dated before the invoice is a `date_anomaly`. |
| Latest plausible payment | 100 days after invoice | `DATE_MAX_LAG_DAYS` | A payment later than this is a `date_anomaly`. |

**Fuzzy confidence formula:** `0.6 x (vendor similarity / 100) + 0.4 x amount score`, where `amount score = max(0, 1 - amount % diff / 0.10)`.

Worked example: vendor similarity 75 and an 8% amount gap gives `0.6 x 0.75 + 0.4 x 0.2 = 0.53`, which is below 0.55, so the pair stays unmatched. At a 7% gap it gives 0.57 and is accepted. Both cases are tested.

**Assignment:** accepted fuzzy pairs are sorted by confidence, highest first, and each invoice and each payment is used once (greedy assignment).

### 5.2 Data validation (`src/ingest.py`)

| Check | Rule | Quality report key |
|---|---|---|
| Date | Not a valid date | `invalid_date` |
| Amount | Not a number, or 0 or less | `invalid_amount` |
| Currency | Not one of `GBP`, `USD`, `EUR` (`VALID_CURRENCIES`) | `invalid_currency` |
| Vendor | Empty after normalisation | `missing_vendor` |
| Reference (payments only) | No `INV-` number found | `unparseable_reference` |
| Duplicate key | Repeated `invoice_id` or `transaction_id` | `duplicate_invoice_id`, `duplicate_transaction_id` |

Results go to `reports/ingestion_quality_report.json`.

**Quarantine.** A row that fails any check except `unparseable_reference` is blocked: `reconcile.run()` leaves it out of matching and writes it to `reports/quarantined_rows.csv` (constant `BLOCKING_ISSUES` in `ingest.py`). When an ID is repeated, every copy is quarantined, because there is no way to tell which copy is right. A payment quoting a quarantined invoice therefore ends as `unmatched_payment`.

An `unparseable_reference` is expected for bank feeds without an invoice number. Those payments go to Stage 2.

### 5.3 Reporting (`src/report.py`)

| Rule | Value |
|---|---|
| Accuracy floor (`ACCURACY_FLOOR` in `evaluate.py`) | 95%; the pipeline stops below it |
| Fixed exchange rates to GBP (`FX_TO_GBP`) | GBP 1.00, USD 0.79, EUR 0.85 |
| Flagged records (`is_rules_flagged`) | The five statuses listed in section 4 |
| Pass rate | Invoices with a `matched_clean` or `matched_fuzzy` row, divided by all invoices. It excludes matched duplicates, date anomalies and amount mismatches, which were matched but need follow-up. |
| Total flagged exposure | Sum of `exposure_gbp` over records where `is_rules_flagged` is 1 |

### 5.4 Risk level (`src/report.py`)

| Level | Rule |
|---|---|
| High | Status is `unmatched_payment`, or `random_forest_risk` is 0.75 or more |
| Medium | Not High, and `combined_flag` is 1 |
| Low | Everything else |

### 5.5 Machine learning (`src/ml_anomaly.py`)

| Setting | Value |
|---|---|
| Anomaly scenarios used as labels | `amount_mismatch`, `duplicate_payment`, `date_anomaly`, `orphan_payment` |
| Treated as normal | `vendor_typo`, `unpaid_invoice` |
| Features (10) | amount % diff, date lag, match confidence, match method, has payment, has invoice, invoice amount, payment amount, duplicate group, vendor similarity |
| Isolation Forest | 300 trees, contamination set from the true anomaly rate (limited to 0.01 to 0.30), random seed 42, never sees labels |
| Random Forest | 300 trees, max depth 8, balanced class weights, random seed 42 |
| Random Forest evaluation | 70/30 train/test split, stratified; metrics are reported on the 30% test set |
| Random Forest flag | Probability of 0.5 or more |

Limits of this setup are in the README under "Honest Limitations".
