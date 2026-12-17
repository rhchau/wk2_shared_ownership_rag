# Approved MVP term-unit catalog

**Date:** 2026-12-17. **Scope:** 11 configurable term-unit definitions, two hypothetical owners for the class demo. This is the catalog for the class implementation. Exact code contracts and tests may be refined by Codex without expanding scope.

| ID | Lifecycle | Name | Primary category | Value type | Covered concepts |
| --- | --- | --- | --- | --- | --- |
| ACQ-01 | Acquisition | Capital contribution | Financial obligation | USD per party | Initial capital contributed by each party |
| ACQ-02 | Acquisition | Financing responsibility | Financial obligation | Percentage allocation | Internal allocation of financing payments; does not change lender obligations |
| ACQ-03 | Acquisition | Equity interest | Economic entitlement | Percentage allocation | Proposed ownership/equity allocation independent of other shares |
| TEN-01 | Tenure | Occupancy rights | Right to use | Enum per party + optional note | Full, partial, none; descriptive not legal enforcement |
| TEN-02 | Tenure | Property carrying cost allocation | Financial obligation | Percentage allocation | Property tax, HOA fees, property insurance |
| TEN-03 | Tenure | Maintenance cost allocation | Stewardship/financial obligation | Percentage allocation | Plumbing repairs, landscaping, other upkeep |
| TEN-04 | Tenure | Improvement approval rights | Governance right | Enum | Individual A, individual B, joint approval, undecided |
| TEN-05 | Tenure | Usage cost allocation | Financial obligation | Percentage allocation | Electricity, water, gas, internet |
| DIS-01 | Disposition | Transfer rights | Right to transfer | Enum per party + optional note | Unrestricted or conditional proposal, not determination of legality |
| DIS-02 | Disposition | Exit mechanism | Right to transfer | Enum | Joint sale, explore buyout, undecided |
| DIS-03 | Disposition | Net proceeds allocation | Economic entitlement | Percentage allocation | Allocation of modeled positive net sale proceeds |

## Data contract principles

- One reusable catalog definition per stable term ID, separate from a configured instance in a named term-sheet version; catalog supplies labels, lifecycle, category, type, validation and relevant reference IDs. Do not create a coding module per term.
- Reuse the same percent-allocation input, validation, rendering and export components. Both values between 0 and 100, sum exactly 100 when confirmed. Confirm values explicitly; a null/unresolved value is not zero. For capital use nonnegative Decimal currency values. Enum values must come from configured allowed options; keep optional conditions descriptive.
- Contextual attributes: asset purchase price, loan amount, acquisition costs, monthly financing payment, monthly or annual amounts by expense category, hypothetical sale price, remaining loan, and selling costs. Scope all periods and units explicitly. No automatic inference from equity to other allocations.
- Tenure calculator reuses allocation logic for financing, carrying, maintenance and usage separately, showing category subtotals and aggregate costs by party. Never count HOA-covered upkeep twice. Ask for missing confirmed inputs or show only a clearly labeled partial subtotal, not an all-in total. Acquisition costs may be shown separately unless an explicit allocation is available. Exit sale calculation uses explicit net proceeds allocation, not assumed equity ratio; deficit is not distributed automatically.
- Non-binding educational model; no lender, property title, enforceability, negotiation or legal instrument determination. Detailed advanced variations excluded from class scope.

## Corpus mapping

Create or select approximately 8–12 reviewed educational documents/cards covering these definitions, including a shared cost-allocation explainer that covers TEN-02, TEN-03, TEN-05. Record verified citations, licensing, limitations and coverage. The catalog is structured authority for valid term IDs/inputs; reference RAG is the source for explanations, not for inventing agreed terms.
