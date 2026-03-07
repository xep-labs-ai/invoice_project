# Data Model

## Purpose

This document describes the proposed Django/PostgreSQL data model for the project.

The goals are:

- explicit billing domain language
- reproducible invoices
- immutable pricing history
- auditable quota ingestion
- future support for additional billable resource types

---

## Base Models

## `TimestampedModel`

Abstract base for **mutable models**.

Fields:

- `created_at`
- `updated_at`

Recommended behavior:

- `created_at = auto_now_add=True`
- `updated_at = auto_now=True`

---

## `CreatedAtModel`

Abstract base for **insert-only / immutable models**.

Fields:

- `created_at`

Recommended behavior:

- `created_at = auto_now_add=True`

Use for: StorageHotelDailyQuota, QuotaIngestionEvent, InvoiceLine, InvoiceDailyCost, ResourcePrice.

---

## `ResourceModel`

Abstract base for billable IT resources.

Fields:

- `billing_account` (nullable FK in order to support unassigned resources)
- `name`
- `status`

Status values:

- `UNASSIGNED`
- `ACTIVE`
- `RETIRED`

Rule:

A resource is billable only when:

- `status == ACTIVE`
- `billing_account_id is not null`

Recommended reusable helper:

```python
@property
def is_billable(self) -> bool:
    return (
        self.status == self.ResourceStatus.ACTIVE
        and self.billing_account_id is not None
    )
```

---

## Core Models

## `BillingAccount`

Represents the billing entity.

Suggested fields:

- `id`
- `name`
- `org_identifier`
- `price_list`
- `created_at`
- `updated_at`

Recommended constraints:

- non-null `price_list`
- optional unique `org_identifier` if it is a real business identifier

---

## `StorageHotel`

Represents a filesystem resource.

Inherits from `ResourceModel`.

Suggested fields:

- `id`
- `billing_account`
- `name`
- `filesystem_identifier`
- `quota_unit`
- `status`
- `deleted_at`
- `created_at`
- `updated_at`

`quota_unit` values:

- `KB` — decimal (1 TB = 1,000,000,000 KB)
- `KIB` — binary (1 TB = 976,562,500 KiB)

This field determines how `quota_raw` values from daily snapshots are converted to TB for billing.

Recommended constraints:

- unique `filesystem_identifier`

Recommended indexes:

- `(billing_account_id, status)`
- `(filesystem_identifier)`

Notes:

- `deleted_at` is a lifecycle field specific to the resource
- keep it on `StorageHotel`, not on every base model
- `deleted_at` is exclusive — the deletion day itself is NOT billable

---

## `StorageHotelDailyQuota`

Represents one immutable daily quota snapshot.

Inherits from `CreatedAtModel`.

Suggested fields:

- `id`
- `storage_hotel`
- `date`
- `quota_raw`
- `created_at`

`quota_raw` stores the raw value in the unit specified by the parent StorageHotel's `quota_unit` field.

Recommended constraints:

- unique constraint on `(storage_hotel_id, date)`

Recommended indexes:

- `(storage_hotel_id, date)`

Notes:

- snapshots are insert-only
- duplicate day ingestion must fail

---

## `QuotaIngestionEvent`

Stores raw ingestion data for audit/debug purposes.

Inherits from `CreatedAtModel`.

Suggested fields:

- `id`
- `storage_hotel`
- `date`
- `raw_payload`
- `normalized_quota_raw`
- `request_id`
- `created_at`

Recommended indexes:

- `(storage_hotel_id, date)`
- optional `(request_id)` if used for tracing

Why keep this model:

- supports debugging
- preserves original payloads
- makes billing disputes easier to investigate

---

## Pricing Models

## `PriceList`

Suggested fields:

- `id`
- `name`
- `created_at`
- `updated_at`

Notes:

- assigned to many billing accounts
- a billing account has exactly one active price list in v1

---

## `ResourcePrice`

Effective-dated pricing row.

Inherits from `CreatedAtModel`.

Suggested fields:

- `id`
- `price_list`
- `resource_type`
- `price_nok_per_tb_year`
- `discount_price_nok_per_tb_year`
- `discount_threshold_tb`
- `effective_from`
- `effective_to`
- `created_at`

Recommended constraints:

- no overlapping ranges for the same `(price_list, resource_type)` — enforced at application level

Recommended validation rules:

- `effective_from <= effective_to` when `effective_to` is not null
- discount price should not exceed normal price unless explicitly allowed
- threshold should be non-negative

Recommended indexes:

- `(price_list_id, resource_type, effective_from)`

Notes:

- rows should be immutable in practice
- create new rows for new effective periods

---

## Invoice Models

## `Invoice`

Represents one billing document.

Suggested fields:

- `id`
- `invoice_number`
- `billing_account`
- `period_start`
- `period_end`
- `currency`
- `status`
- `metadata`
- `created_at`
- `finalized_at`

Suggested statuses:

- `draft`
- `finalized`

Recommended indexes:

- `(billing_account_id, period_start)`
- `(status, created_at)`

Recommended validation:

- `period_start <= period_end`

Numbering recommendation:

- `INV-YYYY-000001`

Best practice:

- allocate invoice number at finalization time, not draft time

---

## `InvoiceLine`

Represents one billed resource within an invoice.

Inherits from `CreatedAtModel`.

Suggested fields:

- `id`
- `invoice`
- `resource_type`
- `resource_id`
- `description`
- `total_quota_days_tb`
- `total_cost_nok`
- `metadata`
- `created_at`

`resource_id` + `resource_type` are plain fields (no FK) for future resource type extensibility.

Why keep this line explicit:

- customer-facing clarity
- JSON export clarity
- easier debugging
- future support for mixed resource invoices

---

## `InvoiceDailyCost`

Snapshot of daily billing math.

Inherits from `CreatedAtModel`.

Suggested fields:

- `id`
- `invoice`
- `resource_id`
- `resource_type`
- `date`
- `quota_raw`
- `quota_tb`
- `discount_applied`
- `price_used_nok_per_tb_year`
- `daily_cost_nok`
- `created_at`

`resource_id` + `resource_type` are plain fields (no FK) for future resource type extensibility.

Recommended constraints:

- unique `(invoice_id, resource_id, date)`

Why keep this table:

- makes invoice debugging straightforward
- preserves exact daily calculation inputs
- supports customer-facing transparency if needed

---

## Relationship Summary

```text
BillingAccount 1---* StorageHotel
BillingAccount 1---1 PriceList

StorageHotel 1---* StorageHotelDailyQuota
StorageHotel 1---* QuotaIngestionEvent

PriceList 1---* ResourcePrice

BillingAccount 1---* Invoice
Invoice 1---* InvoiceLine
Invoice 1---* InvoiceDailyCost
```

---

## Resource Typing Strategy

In v1 only one resource type exists:

- `STORAGE_HOTEL_QUOTA`

Still, keep `resource_type` explicit in pricing and invoice rows because it will make future extension much easier.

Examples of future values:

- `STORAGE_HOTEL_QUOTA`
- `VM_CPU`
- `VM_MEMORY`
- `BACKUP_QUOTA`

---

## Constraint Strategy

Prefer database constraints where possible.

Use:

- `UniqueConstraint`
- regular indexes
- model validation for cross-field rules

Do not rely only on serializer validation for critical domain rules.

---

## Precision Strategy

Use `Decimal` for:

- prices
- thresholds
- quota conversions persisted in invoice snapshots if stored as TB
- all money calculations

Do not use float for billing math.

---

## Recommended Implementation Order

1. base models
2. `BillingAccount`
3. `StorageHotel`
4. `StorageHotelDailyQuota`
5. `PriceList`
6. `ResourcePrice`
7. `Invoice`
8. `InvoiceLine`
9. `InvoiceDailyCost`
10. `QuotaIngestionEvent`
