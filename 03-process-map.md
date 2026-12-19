# Process Maps: Current versus Improved Flow

## 1. Current flow (manual till reconciliation, as I observed it at a Shell station)

This is a retail cash and card process, not AP. It is included because it is where the reconciliation problem first became clear to me.

```mermaid
flowchart TD
    A[Customer pays] --> B{Payment type}
    B -->|Card or Apple Pay| C[Amount recorded by till system]
    C --> D[Reconciled automatically]
    B -->|Cash| E[Cash option selected; system calculates expected cash]
    E --> F[End of shift: staff count physical cash]
    F --> G[Counted amount entered into system]
    G --> H{System total equals counted total?}
    H -->|Yes| I[Tallied: shift closed]
    H -->|No| J[Manual investigation of the difference]
    J --> K[Causes found late, e.g. counting errors or counterfeit notes]
    K --> L[Records corrected and shift closed]
```

**Where it hurts**
- Electronic payments are fine; cash is the exception-heavy part.
- Counting is manual and error-prone.
- Differences are found only at the end of the shift, and causes are found later still.

## 2. Improved flow (the AP reconciliation platform)

```mermaid
flowchart TD
    A[Invoices CSV] --> C[Ingestion and validation]
    B[Payments CSV] --> C
    C -->|Bad rows| Q[Quarantined and listed in quality report]
    C -->|Valid rows| D[Stage 1: exact match on invoice reference]
    D -->|Matched| F[Status assigned]
    D -->|Unresolved| E[Stage 2: fuzzy match on vendor, amount, date]
    E --> F
    F --> G[ML anomaly scoring]
    G --> H[Summary report, charts, Power BI export]
    H --> I[Manager reviews ranked exceptions]
```

## 3. What changes

| Observed problem | How the platform responds |
|---|---|
| Clean items still handled by people | Stage 1 exact matching clears them automatically |
| Records without a reliable reference need investigation | Stage 2 fuzzy matching resolves many; the rest go to a reasoned exceptions list |
| Problems found late | Validation and anomaly scoring flag them at ingestion and on every run |
| Little visibility of where the risk is | Status distribution, exposure and top-vendor views |

**Limit:** the platform cannot detect counterfeit currency. The Shell example illustrates "bad items found late"; the project addresses the equivalent in payment records (duplicates, mismatches, orphans, date anomalies).
