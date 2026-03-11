# Testing Strategy

## Purpose

This document defines how the project should be tested.

The billing domain is sensitive because small mistakes can produce incorrect invoices, so the testing strategy must prioritize correctness and reproducibility.

---

## Testing Priorities

The highest-risk areas are:

1. pricing period selection
2. daily discount evaluation
3. date-range handling
4. missing quota-day behavior
5. invoice immutability after finalization

---

## Test Layers

## 1. Model tests

Focus on:

- constraints
- validation
- lifecycle semantics

Examples:

- duplicate daily quota row rejected
- overlapping resource price ranges rejected
- resource billability helper behaves correctly

---

## 2. Service tests

This should be the most important layer.

Service tests should cover:

- quota ingestion workflow
- invoice generation workflow
- invoice recalculation workflow
- invoice finalization workflow

Why:

- this is where the real domain logic lives
- service tests stay fast and precise
- they avoid HTTP noise when validating business rules

---

## 3. API tests

Cover:

- request validation
- status codes
- response structure
- endpoint wiring

Examples:

- POST duplicate quota returns 409
- generate invoice returns 422 for missing quota days
- finalize draft invoice returns success
- finalize finalized invoice returns validation error

---

## 4. API convention tests

Cover the structural and contractual rules all endpoints must follow:

- trailing slashes on all URL paths
- list endpoints return paginated response shape (`count`, `results`)
- filtering parameters are accepted and applied correctly
- custom workflow endpoints respond with the expected serializer shape

These tests live in `test_api_conventions.py` and ensure API contract stability independent of business logic.

---

## 5. Invariant tests

Use focused tests to prove system guarantees.

Critical invariants:

- finalized invoices never change
- daily line totals sum correctly to invoice totals
- only active assigned resources are billed
- no day is billed with more than one price row

---

## Core Test Cases

## Pricing

- price selected on `effective_from`
- price selected on `effective_to`
- price changes mid-period
- missing price for a day fails generation

## Discounts

- discount not applied below threshold
- discount applied exactly at threshold
- discount applied above threshold
- discount transitions within the same invoice

## Unit conversion

- KB quota_unit converts correctly to TB
- KIB quota_unit converts correctly to TB
- discount threshold evaluated correctly for both units

## Leap year handling

- daily cost uses /365 for non-leap year days
- daily cost uses /366 for leap year days
- invoice spanning two years uses correct divisor per day

## Date ranges

- one-day invoice
- full month invoice
- arbitrary mid-month to mid-month invoice
- invalid range where start > end rejected

## Missing quota data

- default behavior fails
- autofill behavior succeeds
- autofill with no prior quota fails for that resource
- force behavior succeeds with metadata marker
- force + autofill combined: autofill takes priority

## Resource lifecycle

- deleted_at is exclusive: deletion day is NOT billed
- only ACTIVE resources with billing_account are billed

## Invoice lifecycle

- draft can be recalculated
- finalized cannot be recalculated
- finalized snapshot remains stable

---

## Fixture Recommendations

Create fixtures/factories for:

- billing account
- price list
- resource prices
- storage hotel
- daily quota history
- invoice

Keep fixture data small and explicit.

Prefer domain-readable values such as:

- 9 TB
- 10 TB
- 500 NOK
- 400 NOK

This makes failures easier to understand.

---

## Precision Rules in Tests

Use `Decimal`, not float.

When asserting money values:

- define expected values explicitly
- round only at the same stage used in production

Do not write tests that accidentally hide precision issues by using floats.

---

## Suggested Test Organization

```text
apps/billing/tests/
  test_models.py
  test_services_generate_invoice.py
  test_services_finalize_invoice.py
  test_api_invoices.py
  test_api_billing_accounts.py
  test_api_conventions.py

apps/ingest/tests/
  test_services_ingest_quota.py
  test_api_quota_ingestion.py
```

If the files become too large, split by feature.

---

## Minimum Confidence Suite for v1

Before calling v1 usable, the suite should include at least:

- duplicate snapshot test
- overlapping price test
- daily discount threshold transition test
- price change mid-period invoice test
- missing day failure test
- autofill success test
- autofill with no prior quota failure test
- force + autofill combined behavior test
- KB vs KIB unit conversion test
- leap year daily cost divisor test
- deleted_at exclusion test (deletion day not billed)
- finalized invoice immutability test

---

## Recommended Tooling

Use:

- `pytest`
- Django test database
- factories/fixtures
- transactional tests where appropriate

For the billing algorithm, prioritize plain service tests over full-stack API tests.
