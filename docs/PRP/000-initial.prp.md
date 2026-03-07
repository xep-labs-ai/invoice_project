# Storage Hotels Quota Invoicing API (v1)

## Owner
Engineering (Django API)

---

# One-liner

Build a **Django REST API** that ingests **daily filesystem quota snapshots (KB)** and produces **reproducible invoices** for **billable IT resources**, using **effective-dated pricing**, **daily discount evaluation**, and **auditable daily cost breakdowns**.

The system is designed to support **~10,000 resources** and future resource types beyond storage.

---

# Core Domain Principle

The system bills **IT resources**.

A **Resource** is:

- something owned by a **BillingAccount**
- something that can participate in **invoicing**
- something that follows a **resource lifecycle**

All billable resources inherit from:

`ResourceModel`

Examples of future resources:

- StorageHotel
- VirtualMachine
- CPUAllocation
- MemoryAllocation
- BackupResource
- NetworkAllocation

---

# Goals

## G1 — Resource-centric billing system

Provide a generic billing engine where **billable IT resources** can be invoiced.

In **v1**, only one resource type exists:

`StorageHotel` (filesystem quota)

---

## G2 — Daily quota ingestion

Accept daily quota snapshots.

Constraints:

- max **1 snapshot per resource per day**
- snapshots are **immutable**
- ingestion happens via **API push**

---

## G3 — Effective-dated pricing

Allow price changes during the year.

Example:

```text
01-01-2026 → 30-05-2026
500 NOK / TB / year

01-06-2026 → ∞
600 NOK / TB / year
```

The billing engine must automatically apply the correct price per day.

---

## G4 — Daily discount logic

Discounts are evaluated **per day**.

Example:

```text
discount_threshold_tb = 10
```

Rules:

```text
quota >= threshold → discounted price
quota < threshold → normal price
```

The discount applies to **all TB for that day**.

---

## G5 — Arbitrary billing ranges

Invoices may cover **any date range**.

Examples:

```text
01-01-2026 → 31-01-2026
04-02-2026 → 08-11-2026
15-03-2026 → 21-03-2026
```

The system must correctly prorate billing.

---

## G6 — Reproducible invoices

Once finalized:

- invoice totals **never change**
- pricing snapshots are stored
- daily calculations are stored

This guarantees **auditability**.

---

# Non-Goals (v1)

- Authentication / authorization
- PDF invoice generation
- Usage-based billing
- External accounting integrations
- CPU/RAM billing (future)

---

# Definitions

## BillingAccount

Represents a **billing entity** such as:

- organization
- department
- project

---

## Resource

A **billable IT entity**.

Example:

`StorageHotel`

Resources have lifecycle states:

```text
UNASSIGNED
ACTIVE
RETIRED
```

Only **ACTIVE resources with a billing account** are billable.

---

## StorageHotel

Represents a **filesystem resource**.

Each StorageHotel:

- belongs to exactly **one BillingAccount**
- produces **daily quota snapshots**

---

## Daily quota snapshot

One daily record containing:

```text
date
quota_kb
```

Constraint:

```text
(storage_hotel_id, date) UNIQUE
```

---

## PriceList

Pricing configuration assigned to BillingAccounts.

Each BillingAccount has **exactly one price list**.

---

## ResourcePrice

Effective-dated price definition.

Fields:

```text
price_nok_per_tb_year
discount_price_nok_per_tb_year
discount_threshold_tb
effective_from
effective_to
```

---

## Invoice

Billing document containing:

- billing account
- time range
- line items
- daily cost breakdown

States:

```text
draft
finalized
```

---

# Key System Decisions

## Timezone

All dates use:

`Europe/Oslo`

---

## Units

Snapshots are received in:

`KB`

Billing calculations use:

`TB`

Conversion rule:

```text
quota_tb = quota_raw / conversion_constant
```

The conversion constant depends on the StorageHotel's `quota_unit` field:

```text
KB  → KB_PER_TB  = 1,000,000,000
KIB → KIB_PER_TB = 976,562,500  (1,000,000,000,000 / 1024)
```

Both constants and the conversion logic must be defined in a shared `utils.py`.

---

## Snapshot immutability

Snapshots cannot be updated.

If a snapshot exists for:

```text
(storage_hotel_id, date)
```

then new ingestion attempts must **fail**.

---

## Missing quota days

Default behavior:

`invoice generation fails`

Optional flags:

```text
force=true
autofill_missing_days=true
```

Autofill rule:

`carry forward last known quota`

Combined flag behavior:

When both `force=true` and `autofill_missing_days=true`, autofill takes priority.

Autofill lookback rule:

If no prior quota snapshot exists for a resource, autofill fails for that resource.

---

## Pricing immutability

`ResourcePrice` rows are **never modified** once used.

New pricing requires inserting new rows with new effective dates.

---

## Invoice immutability

Finalized invoices are **immutable**.

Stored snapshot data includes:

- line items
- daily calculations
- applied prices
- applied discounts

---

# Billing Algorithm

Billing is calculated **per day**.

## Daily calculation

For each resource and each day:

1. Load quota snapshot
2. Convert raw quota → TB (using resource's `quota_unit`)
3. Determine if discount applies
4. Fetch effective price
5. Compute daily cost

Formula:

```text
daily_cost = quota_tb × price_per_tb_year / days_in_year(day)
```

Where `days_in_year(day)` returns 365 or 366 based on the year of the billed day.

---

## Invoice total

```text
invoice_total = Σ daily_cost
```

---

## Rounding

Internal calculations use **high-precision decimals**.

Customer-visible totals:

`2 decimals NOK`

---

# Data Model

## Django Apps

```text
billing/
ingest/
```

---

# Base Models

## TimestampedModel

Abstract base for **mutable models**.

Fields:

```text
created_at
updated_at
```

## CreatedAtModel

Abstract base for **insert-only / immutable models**.

Fields:

```text
created_at
```

Use `CreatedAtModel` for: StorageHotelDailyQuota, QuotaIngestionEvent, InvoiceLine, InvoiceDailyCost, ResourcePrice.

---

## ResourceModel

Abstract base for **billable IT resources**.

Fields:

```text
billing_account
name
status
```

Status lifecycle:

```text
UNASSIGNED
ACTIVE
RETIRED
```

Billing rule:

```text
status == ACTIVE
AND billing_account != NULL
```

---

# Models

## BillingAccount

```text
id
name
org_identifier
price_list
created_at
updated_at
```

---

## StorageHotel (inherits ResourceModel)

Represents a filesystem resource.

Fields:

```text
id
billing_account
name
filesystem_identifier
quota_unit
status
created_at
updated_at
deleted_at
```

`quota_unit` values:

```text
KB   (decimal, 1 TB = 1,000,000,000 KB)
KIB  (binary,  1 TB = 976,562,500 KiB)
```

This field determines how `quota_raw` values are converted to TB for billing.

Constraint:

`filesystem_identifier UNIQUE`

---

## StorageHotelDailyQuota

```text
id
storage_hotel
date
quota_raw
created_at
```

`quota_raw` stores the raw value in the unit specified by the parent StorageHotel's `quota_unit` field.

Constraint:

```text
(storage_hotel_id, date) UNIQUE
```

---

## QuotaIngestionEvent

Audit log of ingestion.

```text
id
storage_hotel
date
raw_payload
normalized_quota_raw
request_id
created_at
```

---

## PriceList

```text
id
name
created_at
updated_at
```

---

## ResourcePrice

```text
id
price_list
resource_type
price_nok_per_tb_year
discount_price_nok_per_tb_year
discount_threshold_tb
effective_from
effective_to
created_at
```

Constraint:

`No overlapping price periods (enforced at application level).`

---

## Invoice

```text
id
invoice_number
billing_account
period_start
period_end
currency
status
created_at
finalized_at
metadata
```

Invoice numbering:

`INV-YYYY-000001`

Sequence resets yearly.

---

## InvoiceLine

Represents billing for a single resource.

```text
id
invoice
resource_type
resource_id
description
total_quota_days_tb
total_cost_nok
metadata
```

---

## InvoiceDailyCost

Daily billing breakdown snapshot.

```text
id
invoice
resource_id
resource_type
date
quota_raw
quota_tb
discount_applied
price_used
daily_cost
```

`resource_id` + `resource_type` are plain fields (no FK) for future resource type extensibility.

Constraint:

```text
(invoice_id, resource_id, date) UNIQUE
```

---

# API Design

Base path:

`/api/v1/`

---

## BillingAccounts

```text
POST   /billing-accounts/
GET    /billing-accounts/
GET    /billing-accounts/{id}/
PATCH  /billing-accounts/{id}/
```

---

## StorageHotels

```text
POST   /storage-hotels/
GET    /storage-hotels/
GET    /storage-hotels/{id}/
PATCH  /storage-hotels/{id}/
```

---

## Quota ingestion

`POST /storage-hotels/{id}/quota`

Example payload:

```json
{
  "date": "2026-05-01",
  "quota_raw": 10995116277760
}
```

Duplicate snapshot response:

`409 Conflict`

---

## PriceLists

```text
POST /price-lists/
GET  /price-lists/
GET  /price-lists/{id}/
```

---

## Resource prices

```text
POST /price-lists/{id}/resource-prices
GET  /price-lists/{id}/resource-prices
```

---

## Invoices

Generate invoice:

`POST /invoices/generate`

Payload example:

```json
{
  "billing_account_id": 1,
  "period_start": "2026-01-01",
  "period_end": "2026-01-31",
  "force": false,
  "autofill_missing_days": false
}
```

Recalculate draft:

`POST /invoices/{id}/recalculate`

Finalize invoice:

`POST /invoices/{id}/finalize`

Retrieve invoice:

`GET /invoices/{id}`

Daily breakdown:

`GET /invoices/{id}/daily-breakdown`

---

# Invoice Workflow

## Generate draft

Steps:

1. Identify active resources
2. Validate quota completeness
3. Autofill if requested
4. Compute daily costs
5. Create `InvoiceDailyCost` rows
6. Aggregate into `InvoiceLine`s
7. Create draft invoice

---

## Recalculate draft

Allowed only when:

```text
invoice.status == draft
```

System recalculates everything.

---

## Finalize

Sets:

```text
status = finalized
finalized_at = now
```

Invoice becomes immutable.

---

# Performance Strategy

Target scale:

`~10,000 resources`

Primary heavy operation:

`invoice generation`

---

## Required indexes

```text
StorageHotelDailyQuota(storage_hotel_id, date)
StorageHotel(billing_account_id, status)
StorageHotel(quota_unit)
Invoice(billing_account_id, period_start)
ResourcePrice(price_list_id, effective_from)
```

---

## Batch processing

Invoice generation should process resources in batches:

`500 – 2000 resources`

to prevent large memory usage.

---

# Error Handling

Duplicate quota snapshot:

`409 Conflict`

Missing quota days:

`422 Unprocessable Entity`

No price available:

`422 Unprocessable Entity`

---

# Testing Strategy

## Unit tests

- price period resolution
- discount logic
- prorated billing
- rounding behavior

---

## API tests

- duplicate quota ingestion
- invoice generation with price changes
- discount threshold crossing
- missing quota handling

---

## Invariant tests

Ensure finalized invoices never change.

---

# Milestones

## M0 — Project skeleton

- Django project
- base models
- migrations

---

## M1 — Resource ingestion

- quota ingestion API
- ingestion event logging

---

## M2 — Billing engine

- daily billing algorithm
- invoice generation

---

## M3 — Invoice lifecycle

- draft
- recalc
- finalize

---

## M4 — Hardening

- indexing
- error handling
- operational documentation

---

# Future Extensions

- additional resource types
- usage billing
- accounting integrations
- invoice export (PDF / CSV)
- billing dashboards

---

# Resolved Decisions

- **Unit conversion**: StorageHotel has a `quota_unit` field (KB or KIB) that determines the conversion constant to TB
- **Leap year prorating**: use `days_in_year(day)` returning 365 or 366 based on the year of the billed day
- **Invoice number allocation**: assigned at finalization time, not draft time
- **Autofill lookback**: if no prior quota exists for a resource, autofill fails for that resource
- **force + autofill combined**: autofill takes priority
- **deleted_at**: exclusive — the deletion day itself is NOT billable
- **Overlapping price constraint**: enforced at application level, not database exclusion constraint
- **Base models**: `TimestampedModel` for mutable models, `CreatedAtModel` for insert-only models
- **Invoice resource reference**: `resource_id` + `resource_type` as plain fields (no FK) for extensibility
