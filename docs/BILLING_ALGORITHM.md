# Billing Algorithm

## Purpose

This document defines the billing algorithm for v1.

The algorithm is designed to be:

- deterministic
- explainable
- auditable
- reproducible after invoice finalization

In v1, billing applies only to:

- `StorageHotel` quota

---

## Inputs

To generate an invoice, the system needs:

- `billing_account_id`
- `period_start`
- `period_end`
- assigned price list
- billable resources in the selected time range
- daily quota snapshots for each resource
- effective-dated pricing rows

Optional flags:

- `force`
- `autofill_missing_days`

---

## Billable Resource Rule

A resource is billable only if:

- `status == ACTIVE`
- `billing_account_id is not null`

Resources that are:

- unassigned
- retired
- deleted before the billed day

must not contribute cost.

---

## Daily Processing Model

Billing is evaluated one day at a time.

For each day in the invoice range, and for each billable resource:

1. resolve quota for that day and convert to TB using resource's `quota_unit`
2. resolve effective price for that day
3. resolve whether discount applies that day
4. calculate daily cost
5. store daily snapshot row

This daily approach is the simplest way to support:

- arbitrary invoice ranges
- price changes mid-period
- discount changes mid-period
- transparent debugging

---

## Day Resolution

The range is inclusive.

If invoice period is:

- `2026-01-01`
- `2026-01-31`

then 31 daily evaluations must happen.

All date logic uses `Europe/Oslo`.

---

## Quota Resolution

### Normal mode

Load quota snapshot for `(resource, date)`.

If missing:

- fail invoice generation

### Autofill mode

If `autofill_missing_days=true`:

- carry forward the last known quota before the missing day
- if no prior quota snapshot exists for the resource, fail for that resource

### Force mode

If `force=true`:

- allow generation to proceed
- mark invoice metadata as incomplete
- record missing-day details in metadata

### Combined flags

When both `force=true` and `autofill_missing_days=true`, autofill takes priority.

### Default rule

If both `force=false` and `autofill_missing_days=false`, missing data is fatal.

---

## Unit Conversion

Snapshots arrive in a unit determined by the StorageHotel's `quota_unit` field.

Billing uses `TB` (decimal).

Conversion constants:

```text
KB  → KB_PER_TB  = 1,000,000,000
KIB → KIB_PER_TB = 976,562,500  (1,000,000,000,000 / 1024)
```

Formula:

```text
quota_tb = quota_raw / conversion_constant
```

Both constants and the conversion logic must be defined in a shared `utils.py`.

---

## Price Resolution

Find the active `ResourcePrice` row for the billed day where:

- `effective_from <= day`
- `effective_to is null or day <= effective_to`

If no row exists:

- fail invoice generation

If multiple rows overlap:

- treat as invalid configuration
- this should be prevented by constraints/validation earlier

---

## Discount Resolution

Discount is evaluated per day.

Rule:

```text
if quota_tb >= discount_threshold_tb:
    use discount_price_nok_per_tb_year
else:
    use price_nok_per_tb_year
```

Important:

When discount applies, it applies to the full quantity for that day, not only the amount above threshold.

---

## Daily Cost Formula

```text
daily_cost = quota_tb * price_nok_per_tb_year / days_in_year(day)
```

Where `days_in_year(day)` returns 365 or 366 based on the year of the billed day.

This gives a pro-rated daily cost from a yearly price, correctly accounting for leap years.

---

## Leap Year Decision

**Resolved**: use actual days in year.

The `days_in_year(day)` helper returns:

- `366` for leap years
- `365` for non-leap years

Based on the year of the specific day being billed. If an invoice spans two years, each day uses the divisor for its own year.

This is implemented in a shared `utils.py`.

---

## Invoice Total

Sum all daily costs across all included resources.

```text
invoice_total = Σ daily_cost
```

Then aggregate line totals per resource.

Each invoice line should represent one resource.

---

## Snapshot Persistence

For reproducibility, invoice generation must persist:

### Line-level snapshot

Per resource:

- total quota-days
- total cost
- human-readable description
- metadata about pricing periods used if useful

### Daily-level snapshot

Per resource per day:

- quota_raw
- quota_tb
- discount_applied
- price_used
- daily_cost

This is the source of truth for future debugging.

---

## Rounding Strategy

Use `Decimal` internally.

Recommended approach:

- do not round during intermediate daily math more than necessary
- round customer-visible totals to 2 decimals NOK
- use one project-wide rounding rule

Suggested default:

- `ROUND_HALF_UP`

If a customer-friendlier policy is preferred, define it explicitly and never vary it by endpoint.

---

## Missing Data Behavior Matrix

### Default

- missing day -> fail

### `autofill_missing_days=true`

- missing day -> carry forward previous quota
- no prior quota exists -> fail for that resource
- should still record that autofill was used

### `force=true`

- missing day -> continue
- invoice metadata marks result incomplete

### `force=true` + `autofill_missing_days=true`

- autofill takes priority
- autofill fills what it can; if no prior quota exists, resource fails

---

## Draft and Finalized Behavior

### Draft invoice

- may be recalculated
- may be deleted/rebuilt internally
- not yet legally/operationally final

### Finalized invoice

- immutable
- no recalculation
- snapshot rows are fixed

---

## Example

### Inputs

- date range: `2026-01-01` to `2026-01-03`
- quota snapshots:
  - day 1 = 9 TB
  - day 2 = 10 TB
  - day 3 = 10 TB
- normal price = 500 NOK/TB/year
- discount price = 400 NOK/TB/year
- discount threshold = 10 TB

### Daily results

- day 1 -> no discount -> `9 * 500 / days_in_year(2026-01-01)`
- day 2 -> discount -> `10 * 400 / days_in_year(2026-01-02)`
- day 3 -> discount -> `10 * 400 / days_in_year(2026-01-03)`

Since 2026 is not a leap year, `days_in_year = 365` for all days.

### Total

```text
invoice_total = (9 * 500 / 365) + (10 * 400 / 365) + (10 * 400 / 365)
```

---

## Future Extension Compatibility

This algorithm structure also works for future resource types if you keep the following stable:

- billability rule
- daily evaluation model
- effective-dated pricing
- persisted daily breakdown snapshots
