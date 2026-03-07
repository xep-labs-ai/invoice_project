# API Design

## Purpose

This document defines the external REST API shape for v1.

The API is internal for now, but should still be designed consistently and predictably.

Base path:

```text
/api/v1/
```

---

## API Style

Use Django REST Framework.

Recommended approach:

- use viewsets for CRUD-heavy resources
- use explicit `APIView` or action endpoints for workflow operations

This keeps the API readable while avoiding forced CRUD patterns for billing workflows.

---

## Common Response Principles

### Success

- return JSON only
- include stable identifiers
- use clear field names
- preserve domain terminology (`billing_account`, `storage_hotel`, `price_list`)

### Errors

Return structured errors with:

- error code
- human-readable message
- optional field-level details
- optional domain context (e.g. missing days)

Example:

```json
{
  "code": "missing_quota_days",
  "message": "Quota data is incomplete for the selected billing period.",
  "details": {
    "storage_hotel_id": 42,
    "missing_dates": ["2026-01-10", "2026-01-11"]
  }
}
```

---

## Billing Accounts

### Create

`POST /billing-accounts/`

Example request:

```json
{
  "name": "Department A",
  "org_identifier": "ABC-123",
  "price_list_id": 1
}
```

### List

`GET /billing-accounts/`

### Retrieve

`GET /billing-accounts/{id}/`

### Update

`PATCH /billing-accounts/{id}/`

---

## Storage Hotels

### Create

`POST /storage-hotels/`

Example request:

```json
{
  "billing_account_id": 1,
  "name": "storage-hotel-01",
  "filesystem_identifier": "fs-001",
  "quota_unit": "KB",
  "status": "active"
}
```

Note:

- `billing_account_id` may be null when the resource is still unassigned
- default status can be `unassigned`
- `quota_unit` values: `KB` (decimal) or `KIB` (binary)

### List

`GET /storage-hotels/`

Recommended filters:

- `billing_account_id`
- `status`
- `filesystem_identifier`

### Retrieve

`GET /storage-hotels/{id}/`

### Update

`PATCH /storage-hotels/{id}/`

Recommended mutable fields:

- `billing_account_id`
- `name`
- `quota_unit`
- `status`
- `deleted_at`

---

## Quota Ingestion

### Submit snapshot

`POST /storage-hotels/{id}/quota`

Example request:

```json
{
  "date": "2026-05-01",
  "quota_raw": 10995116277760
}
```

Behavior:

- create `QuotaIngestionEvent`
- create `StorageHotelDailyQuota`
- reject duplicates for the same day

Example duplicate response:

```json
{
  "code": "duplicate_quota_snapshot",
  "message": "A quota snapshot already exists for this storage hotel and date."
}
```

Recommended status:

- `409 Conflict`

---

## Price Lists

### Create

`POST /price-lists/`

### List

`GET /price-lists/`

### Retrieve

`GET /price-lists/{id}/`

---

## Resource Prices

### Create price row

`POST /price-lists/{id}/resource-prices`

Example request:

```json
{
  "resource_type": "STORAGE_HOTEL_QUOTA",
  "price_nok_per_tb_year": "500.00",
  "discount_price_nok_per_tb_year": "400.00",
  "discount_threshold_tb": "10.00",
  "effective_from": "2026-01-01",
  "effective_to": "2026-05-31"
}
```

Validation rules:

- no overlapping price periods for the same price list and resource type
- `effective_from <= effective_to`
- threshold >= 0

### List price rows

`GET /price-lists/{id}/resource-prices`

Recommended filters:

- `resource_type`
- `effective_from`
- `effective_to`

---

## Invoices

### Generate draft invoice

`POST /invoices/generate`

Example request:

```json
{
  "billing_account_id": 1,
  "period_start": "2026-01-01",
  "period_end": "2026-01-31",
  "force": false,
  "autofill_missing_days": false
}
```

Expected behavior:

- validate input
- generate draft invoice
- return invoice summary plus line items

### Recalculate draft invoice

`POST /invoices/{id}/recalculate`

Allowed only for draft invoices.

### Finalize invoice

`POST /invoices/{id}/finalize`

Allowed only for draft invoices.

### Retrieve invoice

`GET /invoices/{id}`

Recommended response sections:

- invoice metadata
- line items
- totals
- status

### Retrieve daily breakdown

`GET /invoices/{id}/daily-breakdown`

Purpose:

- debugging
- auditability
- optional customer support review

---

## Filtering and Pagination

For list endpoints, use DRF pagination.

Recommended filters:

- `billing-accounts`: name, org identifier
- `storage-hotels`: billing account, status
- `invoices`: billing account, status, period start/end
- `price rows`: resource type, date overlap

For large list endpoints, return paginated responses consistently.

---

## Endpoint Summary

```text
POST   /billing-accounts/
GET    /billing-accounts/
GET    /billing-accounts/{id}/
PATCH  /billing-accounts/{id}/

POST   /storage-hotels/
GET    /storage-hotels/
GET    /storage-hotels/{id}/
PATCH  /storage-hotels/{id}/

POST   /storage-hotels/{id}/quota

POST   /price-lists/
GET    /price-lists/
GET    /price-lists/{id}/

POST   /price-lists/{id}/resource-prices
GET    /price-lists/{id}/resource-prices

POST   /invoices/generate
POST   /invoices/{id}/recalculate
POST   /invoices/{id}/finalize
GET    /invoices/{id}
GET    /invoices/{id}/daily-breakdown
```

---

## Future API Extensions

Possible future endpoints:

- `GET /storage-hotels/{id}/quota-history`
- `GET /billing-accounts/{id}/invoices`
- `POST /invoices/{id}/export-json`
- `POST /resources/{type}/{id}/retire`
