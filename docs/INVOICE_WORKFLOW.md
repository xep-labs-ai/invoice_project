# Invoice Workflow

## Purpose

This document describes the invoice lifecycle and operational billing workflow.

It exists to make invoice generation behavior predictable and explainable before implementation.

---

## Invoice States

Invoices have two states in v1:

- `draft`
- `finalized`

That is intentionally minimal.

### Draft

A draft invoice:

- has computed totals
- may be recalculated
- may still reflect evolving source data
- is not yet frozen

### Finalized

A finalized invoice:

- is immutable
- cannot be recalculated
- preserves pricing and daily breakdown snapshots
- is the long-term reference for audits

---

## Generate Draft Workflow

### Input

- `billing_account_id`
- `period_start`
- `period_end`
- optional flags:
  - `force`
  - `autofill_missing_days`

### Steps

1. validate date range
2. load billing account
3. load billing account price list
4. load billable resources for the billing account
5. filter resources by lifecycle and deletion rules (`deleted_at` is exclusive — deletion day not billable)
6. validate quota completeness
7. optionally autofill missing days
8. resolve effective prices per day
9. compute daily costs
10. persist daily breakdown
11. aggregate invoice lines
12. persist draft invoice

### Output

- draft invoice
- line items
- daily breakdown rows
- metadata about flags used or incomplete data

---

## Billable Resource Selection

A resource is eligible only if:

- it belongs to the billing account
- it is `ACTIVE`
- it is not logically deleted for the billed day

For `StorageHotel`, practical v1 filtering should be:

- `status == ACTIVE`
- `billing_account_id == target account`
- `deleted_at is null` or billed day is strictly before `deleted_at` (deletion day is NOT billable)

---

## Missing Data Handling

### Default mode

If any required quota day is missing:

- generation fails

### Autofill mode

If enabled:

- missing days are populated by carrying forward the last known quota
- if no prior quota snapshot exists for a resource, autofill fails for that resource

### Force mode

If enabled:

- generation may continue despite missing days
- invoice metadata must record incompleteness clearly

### Combined flags

When both `force=true` and `autofill_missing_days=true`, autofill takes priority.

Recommended metadata examples:

- `missing_days_detected`
- `autofill_used`
- `force_used`

---

## Recalculate Workflow

Recalculation is allowed only while invoice is `draft`.

### Steps

1. verify invoice is draft
2. remove old line snapshots
3. remove old daily snapshots
4. rerun generation logic for the same invoice
5. update totals and metadata

### Why this matters

This supports:

- fixing missing data before finalization
- correcting pricing setup before finalization
- regenerating after quota imports are completed

---

## Finalize Workflow

Finalization freezes the invoice.

### Steps

1. verify invoice is draft
2. verify invoice data is internally consistent
3. assign invoice number if numbering is generated at finalization
4. set `status = finalized`
5. set `finalized_at`

After this:

- no recalculation allowed
- no line edits allowed
- no daily-cost edits allowed

---

## Operational Rule for Numbering

Recommended approach:

- assign invoice number at finalization time

Why:

- draft invoices may be deleted or recalculated
- numbering stays cleaner
- accounting references are allocated only when invoice becomes final

Recommended format:

```text
INV-YYYY-000001
```

---

## Invoice Composition

Each invoice contains:

- one billing account
- one billed period
- one or more line items
- one daily breakdown dataset

Each line item should correspond to one resource in v1.

This makes customer review and debugging easier.

---

## Daily Breakdown Purpose

The daily breakdown is not just a technical artifact.

It provides:

- exact traceability
- customer support evidence
- easier debugging of discount changes
- proof of price-period application

This is especially important because:

- prices can change mid-period
- discounts are daily
- billing windows can be arbitrary

---

## Example Lifecycle

### Scenario

1. generate draft invoice for January
2. generation fails because 2 days are missing
3. operator fills the missing days
4. operator recalculates draft
5. operator reviews totals
6. operator finalizes invoice

This is the intended operational flow.

---

## Recommended Management Commands Later

Even if v1 is API-first, plan for later command support:

- `generate_invoice`
- `recalculate_invoice`
- `finalize_invoice`
- `audit_invoice`
- `autofill_missing_quota_days`

This will help operations and batch workflows later.
