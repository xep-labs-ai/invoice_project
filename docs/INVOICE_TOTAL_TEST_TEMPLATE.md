# Invoice Total Test Template

## Purpose

This document is the **generic test specification** for verifying invoice total correctness across **all resource types**.

Every billable resource type must have a suite of total-verification tests that prove the system produces correct numbers at three layers:

1. **Daily costs** (`InvoiceDailyCost.daily_cost_nok`)
2. **Line totals** (`InvoiceLine.total_cost_nok`)
3. **Invoice total** (`Invoice.total`)

These tests must cover edge cases in rounding, leap years, price transitions, discount thresholds, multi-resource aggregation, and unit conversions.

Resource-specific test scenarios and code examples live in separate files:

- [INVOICE_TOTAL_TESTS_STORAGE_HOTEL.md](INVOICE_TOTAL_TESTS_STORAGE_HOTEL.md)
- [INVOICE_TOTAL_TESTS_VIRTUAL_MACHINE.md](INVOICE_TOTAL_TESTS_VIRTUAL_MACHINE.md)

---

## Rounding Chain

The billing engine applies rounding in a specific order. Tests must verify each layer independently.

```text
daily_cost = quantity_in_unit × price_per_unit_year / days_in_year(day)
           → stored at FULL PRECISION (10 decimal places in DB)

line_total = Σ daily_cost (for one resource)
           → rounded to 2 decimal places (ROUND_HALF_UP)

invoice_total = Σ line_total (all resources)
              → sum of already-rounded line totals (no further rounding)
```

This means:
- Rounding happens **once per line**, not per day and not at the invoice level.
- The invoice total is an exact sum of rounded line totals.
- Tests must verify that daily costs are stored at full precision and that rounding only appears at the line level.

### Precision assertions

Tests should include **negative assertions** to prove daily costs are NOT prematurely rounded. For any scenario where the daily cost has significant digits beyond 2dp, assert:

```python
# Prove daily cost was stored at full precision, not rounded to 2dp
assert daily_cost != _money_round(daily_cost)
```

### DB storage precision

Daily costs are stored at 10 decimal places in PostgreSQL. The billing engine computes line totals from full-precision Python `Decimal` values (not from stored DB values). When comparing the sum of stored daily costs against the expected full-precision line total, a small tolerance is needed:

```python
# Tolerance accounts for 10dp DB storage truncation across N days.
# At 10dp precision, maximum drift per day is 5e-11.
# Over 300 days: max drift ≈ 1.5e-8, well below 0.01.
assert abs(db_daily_sum - expected_full_precision) < Decimal("0.01")
```

This tolerance is safe because 10dp × any realistic day count produces sub-penny drift.

---

## Generic Test Categories

These apply to **every** resource type that generates invoices. Each resource-specific document must include concrete test scenarios covering all of these categories.

### Category 1: Single Resource, Single Price Period

**Purpose**: Baseline correctness. One resource, constant pricing, no discount transitions.

Scenarios:
- One-day invoice
- Multi-day invoice (e.g., 7 days)
- Full-month invoice (e.g., 31 days)
- Quota below discount threshold (normal price)
- Quota at exact discount threshold (discount price)
- Quota above discount threshold (discount price)

### Category 2: Single Resource, Multiple Price Periods

**Purpose**: Verify price resolution picks the correct price for each day when prices change mid-period.

Scenarios:
- Two price periods in one invoice (price increases)
- Three or more price periods in one invoice
- Price change + discount threshold change simultaneously
- Very short-lived price (1-day effective range)

### Category 3: Multi-Resource, Same Account

**Purpose**: Verify that line totals and invoice totals aggregate correctly when multiple resources are billed together.

Scenarios:
- 2+ resources with identical quota and pricing (verify aggregation math)
- 2+ resources where one qualifies for discount and the other does not
- 2+ resources with different unit types (if applicable to the resource type)

### Category 4: Leap Year and Year-Spanning

**Purpose**: Verify the `days_in_year(day)` divisor switches correctly.

Scenarios:
- Full invoice in a non-leap year (divisor = 365)
- Full invoice in a leap year (divisor = 366)
- Invoice spanning Dec 31 → Jan 1 across leap year boundary (e.g., 2024-12-30 to 2025-01-02)
- Invoice spanning Dec 31 → Jan 1 across non-leap to leap year

### Category 5: Rounding Edge Cases

**Purpose**: Prove the rounding chain does not silently lose or gain money.

Scenarios:
- Quotas producing repeating decimals in division
- Many-day invoices where small rounding errors could accumulate (e.g., 90+ days)
- Values near the 0.005 ROUND_HALF_UP boundary
- Invoice total = sum of individually-rounded lines (not re-rounded)

### Category 6: Deleted / Lifecycle

**Purpose**: Verify `deleted_at` exclusion and resource status filtering affect totals correctly.

Scenarios:
- Resource deleted mid-period (only days before `deleted_at` are billed)
- Resource deleted on day 1 of period (zero billable days)
- Mix of active and retired resources on same account

### Category 7: Integration / Big Scenario

**Purpose**: End-to-end test combining price changes, quota changes, discount transitions, and multiple resources over a long period.

This test should be **the confidence anchor** — if it passes with a hand-verified expected value, the billing engine is trustworthy.

---

## Failure Test Categories

These tests verify that invoice generation **rejects invalid input** and **fails fast** with the correct error type. No invoice, lines, or daily costs should be persisted when generation fails.

Every resource type must include failure tests for all categories below.

### Category F1: Input Validation

**Purpose**: Reject obviously invalid generation requests before any billing logic runs.

Scenarios:

| ID   | Scenario                            | Expected Error             | Why it matters                                       |
|------|-------------------------------------|----------------------------|------------------------------------------------------|
| F1-1 | `period_start > period_end`         | `InvoiceGenerationError`   | Prevents nonsensical date ranges                     |
| F1-2 | No billable resources on account    | `InvoiceGenerationError`   | Account exists but has no ACTIVE resources            |
| F1-3 | All resources are RETIRED           | `InvoiceGenerationError`   | Same as F1-2 — no ACTIVE resources pass the filter   |
| F1-4 | All resources are UNASSIGNED        | `InvoiceGenerationError`   | No `billing_account` set on any resource             |

### Category F2: Missing Price

**Purpose**: Verify that missing or incomplete pricing fails generation cleanly instead of producing wrong totals.

Scenarios:

| ID   | Scenario                                                        | Expected Error       | Detail                                                                 |
|------|-----------------------------------------------------------------|----------------------|------------------------------------------------------------------------|
| F2-1 | No price row exists at all for the resource type                | `MissingPriceError`  | Price list is empty for this resource type                             |
| F2-2 | Price exists but does not cover a day in the billing period     | `MissingPriceError`  | e.g., price effective Jan 1–15, billing period Jan 1–31               |
| F2-3 | Gap between two price periods                                   | `MissingPriceError`  | P1 ends Jan 15, P2 starts Jan 17 — Jan 16 has no price               |
| F2-4 | Price starts after the billing period                           | `MissingPriceError`  | e.g., price effective from Feb 1, billing period is January           |
| F2-5 | Price ended before the billing period                           | `MissingPriceError`  | e.g., price effective_to Dec 31, billing period starts Jan 1          |

Important: generation must fail on the **first day** without a price — it must not produce a partial invoice.

### Category F3: Missing Quota Data

**Purpose**: Verify that missing daily quota snapshots fail generation in default mode, and that autofill fails correctly when no prior data exists.

Scenarios:

| ID   | Scenario                                                        | Flags                            | Expected Error           | Detail                                                                  |
|------|-----------------------------------------------------------------|----------------------------------|--------------------------|-------------------------------------------------------------------------|
| F3-1 | One missing day in the billing period                           | default (no flags)               | `MissingQuotaDaysError`  | Day 2 of 3 is missing                                                   |
| F3-2 | All days missing for a resource                                 | default                          | `MissingQuotaDaysError`  | Resource exists but has zero quota snapshots                            |
| F3-3 | Autofill enabled, no prior quota exists                         | `autofill_missing_days=True`     | `MissingQuotaDaysError`  | No snapshot before period_start and none within period                  |
| F3-4 | Autofill enabled, no prior quota, multiple resources            | `autofill_missing_days=True`     | `MissingQuotaDaysError`  | Resource A has prior quota (OK), Resource B has none (fails whole invoice) |
| F3-5 | Multiple resources, one has missing days                        | default                          | `MissingQuotaDaysError`  | Resource A is complete, Resource B is missing — whole invoice fails     |

### Category F4: Expected Non-Failures (force mode)

**Purpose**: Verify that `force=True` does NOT fail for missing data, but correctly records metadata. These are **not** failure tests — they verify that force mode produces a valid (but incomplete) invoice.

Scenarios:

| ID   | Scenario                                           | Flags                                      | Expected Result                                                |
|------|----------------------------------------------------|--------------------------------------------|----------------------------------------------------------------|
| F4-1 | Missing days with `force=True`                     | `force=True`                               | Invoice created, `metadata.force_used=True`, missing days recorded |
| F4-2 | `force=True` + `autofill_missing_days=True`        | both                                       | Autofill fills what it can, force covers the rest              |
| F4-3 | Autofill succeeds for all days                     | `autofill_missing_days=True`               | Invoice created, `metadata.autofill_used=True`, no errors      |

### Failure test assertions

Every failure test must verify:

1. The correct **exception type** is raised
2. The exception contains **useful context** (e.g., which resource, which days are missing)
3. **No invoice is persisted** — `Invoice.objects.count()` should remain unchanged
4. **No daily costs or lines are persisted** — the transaction must roll back cleanly

```python
# Example failure test pattern
def test_missing_price_fails(self, billing_account, storage_hotel):
    # Setup: quota exists but no price covers the billing period
    StorageHotelDailyQuota.objects.create(
        storage_hotel=storage_hotel,
        date=date(2026, 1, 1),
        quota_raw=10_000_000_000,
    )

    invoice_count_before = Invoice.objects.count()

    with pytest.raises(MissingPriceError):
        generate_invoice(
            billing_account_id=billing_account.pk,
            period_start=date(2026, 1, 1),
            period_end=date(2026, 1, 1),
        )

    # Verify nothing was persisted
    assert Invoice.objects.count() == invoice_count_before
    assert InvoiceDailyCost.objects.count() == 0
    assert InvoiceLine.objects.count() == 0
```

---

## Hand Calculation Format

Every test scenario that asserts a total must include a hand calculation. Use this table format:

```text
Scenario: [name]
Period: YYYY-MM-DD to YYYY-MM-DD
Resource: [name] ([unit])
Price: [normal] NOK/[unit]/year, discount: [discount] NOK/[unit]/year, threshold: [threshold] [unit]

| Day        | Quota (raw)     | Quota ([unit]) | Price  | Discount? | Daily Cost Formula              | Daily Cost       |
|------------|-----------------|----------------|--------|-----------|---------------------------------|------------------|
| 2026-01-01 | [raw_value]     | [converted]    | [X.XX] | [Yes/No]  | [converted] × [price] / [days] | [result]...      |
| ...        | ...             | ...            | ...    | ...       | ...                             | ...              |

Line total (full precision): [sum of daily costs]
Line total (rounded 2dp ROUND_HALF_UP): [rounded value]

Invoice total: [sum of rounded line totals]
```

For multi-resource scenarios, include a separate table per resource, then show the final invoice total as the sum of all rounded line totals.

---

## Pytest Helpers and Fixtures (shared across resource types)

```python
import pytest
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP

from apps.billing.models import (
    BillingAccount,
    Invoice,
    InvoiceDailyCost,
    InvoiceLine,
    PriceList,
    ResourcePrice,
)
from apps.billing.services.generate_invoice import generate_invoice

DB_PRECISION = Decimal("0.0000000001")  # 10 decimal places
TWO_PLACES = Decimal("0.01")


def _db_round(value: Decimal) -> Decimal:
    """Round to DB field precision (10 decimal places)."""
    return value.quantize(DB_PRECISION, rounding=ROUND_HALF_UP)


def _money_round(value: Decimal) -> Decimal:
    """Round to 2 decimal places (line/invoice total precision)."""
    return value.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


@pytest.fixture
def price_list(db):
    return PriceList.objects.create(name="Standard")


@pytest.fixture
def billing_account(db, price_list):
    return BillingAccount.objects.create(
        name="Test Account",
        org_identifier="TEST-001",
        price_list=price_list,
    )
```

---

## Checklist for Adding a New Resource Type

When adding a new billable resource type, create a new `docs/INVOICE_TOTAL_TESTS_<RESOURCE_TYPE>.md` file and ensure it covers:

- [ ] Single resource, single day, all components/units
- [ ] Single resource, multi-day with constant values
- [ ] Discount transition (below → at/above threshold)
- [ ] Multiple price periods in one invoice
- [ ] Price change + threshold change simultaneously
- [ ] Multiple resources of same type on one account
- [ ] Leap year divisor (366 vs 365)
- [ ] Year-spanning invoice
- [ ] Unit conversion edge cases (repeating decimals)
- [ ] Many-day accumulation (90+ days)
- [ ] ROUND_HALF_UP boundary test
- [ ] Big integration test (150+ days, multiple resources, price/quota/discount transitions)
- [ ] Verify all three layers: daily costs, line totals, invoice total
- [ ] Verify invariant: sum of daily costs ≈ line total (within rounding)
- [ ] Verify invariant: invoice total = exact sum of rounded line totals
- [ ] Invalid date range rejected (`period_start > period_end`)
- [ ] No billable resources rejected
- [ ] Missing price for a day raises `MissingPriceError`
- [ ] Price gap between periods raises `MissingPriceError`
- [ ] Missing quota day raises `MissingQuotaDaysError` (default mode)
- [ ] Autofill with no prior quota raises `MissingQuotaDaysError`
- [ ] Multi-resource partial missing data fails the whole invoice
- [ ] Force mode succeeds with metadata for missing days
- [ ] No invoice/lines/daily costs persisted on failure
