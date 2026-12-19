# Business Requirements Document: AP Reconciliation Platform

**Author:** Sridhar Velmani
**Status:** Portfolio project, requirements written retrospectively from the system's features
**Data:** Synthetic (1,200 invoices with deliberately planted discrepancies). No real client or company data was used.

## 1. Purpose

This document states the business problem the platform addresses, who it serves, what it must do, and how success is measured. It sits above the user stories in `02-user-stories.md` and the process maps in `03-process-map.md`.

## 2. Background and problem

Reconciliation is the process of checking that two sets of records agree. In accounts payable (AP), that means matching invoices to the payments made against them.

I first met this problem while working on till and stock reconciliation at a Shell station. Card and Apple Pay transactions reconciled automatically. Cash was the hard part: it had to be counted by hand, entered, and compared with what the system expected, and differences (including counterfeit notes found among the cash) were slow to investigate. The pattern is the same in AP: records with a clean reference match by themselves, while exceptions need people, and problems tend to be found late.

**Problem statement:** Manual reconciliation spends most of its time on exceptions, finds bad items late, and gives managers little visibility of where the risk is.

## 3. Objectives

1. Match invoices to payments automatically wherever the data allows it.
2. Send everything that cannot be matched cleanly to a clear, reasoned exceptions list.
3. Flag unusual records (duplicates, amount and date problems, orphan payments) earlier than a manual spot check would.
4. Give managers and controllers a summary and a dashboard that show where the exceptions and financial exposure are.

## 4. Scope

**In scope**
- Ingestion and validation of invoice and payment records
- Two-stage matching: exact (parsed invoice reference), then fuzzy (vendor name, amount, date)
- Status assignment for every record
- Machine-learning anomaly scoring (Isolation Forest compared with Random Forest)
- Summary report, charts, and a flat export for Power BI

**Out of scope**
- Real company data, live bank feeds, or ERP integration
- Payment approval or posting
- Live currency conversion (fixed rates are used for exposure figures)
- Counterfeit currency detection (the Shell example motivated the project but is not an AP problem)

## 5. Stakeholders

| Stakeholder | Interest |
|---|---|
| AP clerk | Less manual matching; clear exceptions to work through |
| AP manager | Visibility of open exceptions and their causes |
| Finance controller | Confidence in data quality; flagged risk and exposure |
| Auditor | Ability to trace any result back to its source |
| Analyst / maintainer | A repeatable, tested pipeline |

## 6. Business requirements

| ID | Requirement |
|---|---|
| BR-1 | Validate incoming data before matching; quarantine and report bad rows rather than dropping them silently |
| BR-2 | Match invoices to payments using the parsed invoice reference |
| BR-3 | Match remaining items using vendor-name similarity, amount and date, with documented thresholds |
| BR-4 | Assign every invoice and payment exactly one status |
| BR-5 | Flag amount mismatches, duplicate payments, date anomalies, unmatched invoices and orphan payments |
| BR-6 | Score anomalies with machine learning and report how well the models perform |
| BR-7 | Report status distribution, financial exposure, monthly trend and top vendors; export a flat file for Power BI |
| BR-8 | Provide a single-command run and automated tests on the matching logic |

## 7. Success measures (from the current build)

| Measure | Result |
|---|---|
| Reconciliation accuracy against ground truth | 97.6% |
| Orphan payment detection | 90% (36 of 40) |
| Records needing no follow-up | 74.9% |
| Financial exposure flagged | GBP 3.95M across 444 records |
| Random Forest F1 / Isolation Forest ROC-AUC | 0.942 / 0.830 |

## 8. Assumptions, constraints and risks

- The data is synthetic, so results show the method works on known patterns, not performance on real company data.
- The Random Forest's high score partly reflects that its features come from the same signals used to define the labels.
- The Isolation Forest contamination setting used the true anomaly rate from the synthetic data; a real deployment would have to estimate it.
- Fuzzy matching uses a greedy approach and can rarely produce a false match on orphan payments.
- Fixed exchange rates are used for exposure reporting.
