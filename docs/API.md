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

## API Documentation Endpoints

Interactive API documentation is available without authentication at three endpoints:

### OpenAPI Schema

`GET /api/schema/`

Returns the full OpenAPI 3.0 schema in YAML format. This is the machine-readable specification for all endpoints, parameters, and response shapes.

### Swagger UI

`GET /api/docs/`

Interactive API explorer with built-in request testing. Allows browsing endpoints, viewing request/response examples, and executing test calls.

### Redoc

`GET /api/redoc/`

Alternative documentation UI with a focus on readability and organization. Useful for reviewing the complete API contract in a browsable format.

### Implementation

The documentation is generated automatically from the API code using `drf-spectacular`. The UI assets are bundled locally (sidecar approach), with no external CDN dependencies.

For production deployment, run:

```bash
python manage.py collectstatic
```

This copies sidecar UI assets to the static directory for serving.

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

Filters:

- `billing_account`: filter by billing account ID
- `status`: filter by resource status (unassigned, active, retired)
- `filesystem_identifier`: filter by filesystem identifier

Example: `?billing_account=1&status=active`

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

### Quota History

`GET /storage-hotels/{id}/quota-history`

Returns paginated daily quota snapshots for the storage hotel.

Filters:

- `date`: exact date or date range (use `__gte` and `__lte`)

Example: `?date__gte=2026-01-01&date__lte=2026-01-31`

Returns `404` if storage hotel does not exist.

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

### List invoices

`GET /invoices/`

Returns paginated lightweight invoice summaries (without nested line items).

Filters:

- `billing_account`: filter by billing account ID
- `status`: filter by invoice status (draft, finalized)
- `period_start`: filter by period start date (use `__gte` and `__lte`)
- `period_end`: filter by period end date (use `__gte` and `__lte`)

Example: `?billing_account=1&status=draft&period_start__gte=2026-01-01`

Ordered by `-created_at` (newest first).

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

Filtering is provided by `django-filter` with the following convention:

- exact match: `?field=value`
- greater than or equal: `?field__gte=value`
- less than or equal: `?field__lte=value`
- exact date or datetime: `?field=value`

Example: `?billing_account=1&status=draft&period_start__gte=2026-01-01`

Recommended filters by endpoint:

- `billing-accounts`: name, org identifier
- `storage-hotels`: billing_account, status, filesystem_identifier
- `invoices`: billing_account, status, period_start, period_end
- `price rows`: resource_type, effective_from, effective_to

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
GET    /storage-hotels/{id}/quota-history

POST   /storage-hotels/{id}/quota

POST   /price-lists/
GET    /price-lists/
GET    /price-lists/{id}/

POST   /price-lists/{id}/resource-prices
GET    /price-lists/{id}/resource-prices

POST   /invoices/generate
GET    /invoices/
POST   /invoices/{id}/recalculate
POST   /invoices/{id}/finalize
GET    /invoices/{id}
GET    /invoices/{id}/daily-breakdown
```

---

## Future API Extensions

Possible future endpoints:

- `GET /billing-accounts/{id}/invoices`
- `POST /invoices/{id}/export-json`
- `POST /resources/{type}/{id}/retire`
