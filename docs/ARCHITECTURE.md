# Architecture Overview

## Purpose

This document describes the high-level architecture of the Storage Hotels Quota Invoicing API and how the main modules collaborate.

This project is intentionally designed as an **API-only Django service** with a small number of clearly separated domains:

- resource catalog
- quota ingestion
- pricing
- invoice generation
- invoice persistence

---

## Architectural Style

The service should use a **modular monolith** architecture.

That means:

- one deployable Django application
- multiple internal apps with clear boundaries
- one PostgreSQL database
- explicit service-layer orchestration for billing workflows

This is the right starting point because:

- the domain is still evolving
- consistency matters more than distributed scaling
- invoice generation needs strong transaction boundaries
- future extraction is still possible if boundaries are clean

---

## Top-Level Components

### 1. `billing` app

Owns the core billing domain:

- `BillingAccount`
- `PriceList`
- `ResourcePrice`
- `Invoice`
- `InvoiceLine`
- `InvoiceDailyCost`
- `StorageHotel`
- `StorageHotelDailyQuota`

Responsibilities:

- resource catalog
- pricing rules
- invoice lifecycle
- billing calculations
- invoice reproducibility

---

### 2. `ingest` app

Owns ingestion concerns:

- `QuotaIngestionEvent`
- quota submission API
- validation of daily snapshot uniqueness
- payload auditing

Responsibilities:

- accept inbound quota pushes
- normalize payloads
- reject duplicates
- preserve raw payloads for debugging

---

## Resource Architecture

In v1 the only real resource is:

- `StorageHotel`

This model inherits from `ResourceModel`.

The intent of `ResourceModel` is explicit:

- all billable IT resources inherit from it
- all such resources belong to a billing lifecycle
- all such resources can participate in invoicing

Future resource types should follow the same contract:

- belong to a `BillingAccount` or remain explicitly unassigned
- carry lifecycle status
- become billable only when active and assigned

---

## Recommended Internal Layers

The codebase should stay simple but explicit.

### Models

Use Django models for persistence and core constraints.

### Serializers

Use DRF serializers for:

- input validation
- output rendering
- request schema clarity

### Services

Use service modules for workflows that span multiple models.

Examples:

- `generate_invoice(...)`
- `recalculate_invoice(...)`
- `finalize_invoice(...)`
- `ingest_storage_hotel_quota(...)`

This keeps complex business logic out of:

- views
- serializers
- model `save()` methods

### Views

Use DRF viewsets for CRUD-heavy resources.

Use explicit API views for workflow endpoints such as:

- invoice generation
- invoice recalculation
- invoice finalization
- quota ingestion

---

## Why Service Layer Matters Here

This project contains domain rules that should not live in HTTP views.

Examples:

- apply effective-dated pricing
- evaluate discounts per day
- detect missing quota days
- build invoice breakdown rows
- enforce draft/finalized transitions

These workflows should be isolated so they are:

- testable without HTTP
- reusable from CLI/management commands later
- easier to reason about

---

## Data Flow

### Quota ingestion flow

1. client pushes quota snapshot
2. request validated
3. raw payload stored in `QuotaIngestionEvent`
4. normalized row stored in `StorageHotelDailyQuota`
5. duplicate-day conflict rejected

### Invoice generation flow

1. choose `BillingAccount` and date range
2. select billable resources
3. validate missing days
4. fetch effective prices
5. compute daily cost rows
6. aggregate invoice lines
7. create draft invoice

### Invoice finalization flow

1. validate draft state
2. persist finalized timestamp
3. freeze invoice snapshot

---

## Transaction Boundaries

Use database transactions for all workflows that create or update multiple rows together.

Examples:

- quota ingestion
- invoice generation
- invoice recalculation
- invoice finalization

Invoice generation should either:

- complete fully
- or roll back fully

There should be no partially generated invoice state.

---

## State Transitions

### Resource state

`ResourceModel.status`

- `UNASSIGNED`
- `ACTIVE`
- `RETIRED`

Billable condition:

- `status == ACTIVE`
- `billing_account is not null`
- `deleted_at is null` or billed day is strictly before `deleted_at` (deletion day is NOT billable)

### Invoice state

`Invoice.status`

- `draft`
- `finalized`

Allowed transitions:

- `draft -> finalized`

Recalculation is allowed only while draft.

---

## Why Not Split Into Microservices Yet

Do not split the system now.

Reasons:

- pricing and invoices need strong consistency
- most traffic is not high-volume web traffic
- operational complexity would increase too early
- PostgreSQL can comfortably support this scale

The right optimization is **clean boundaries inside one service**, not more services.

---

## Recommended Package Layout

```text
config/
apps/
  billing/
    models/
    services/
    selectors/
    api/
      serializers.py
      views.py
      filters.py
      urls.py
      schema.py
    tests/
  ingest/
    models/
    services/
    api/
      serializers.py
      views.py
      filters.py
      urls.py
      schema.py
    tests/
docs/
  PRP/
```

Each `api/` package follows this standard layout. See `docs/API.md` for the full convention.

If you prefer a flatter structure, keep it simple, but still separate:

- models
- services
- API
- tests

---

## Architectural Rules

1. Do not put billing workflows inside views.
2. Do not put multi-step domain logic inside serializers.
3. Do not rely on model `save()` side effects for invoice generation.
4. Keep pricing immutable through new effective-dated rows.
5. Keep finalized invoices immutable.
6. Preserve raw ingestion payloads.
7. Use explicit database constraints, not only Python validation.

---

## Future Evolution Path

This architecture supports:

- more resource types
- usage billing
- background recalculation jobs
- PDF generation
- accounting export
- auth and permission layers

Without forcing a redesign of the core domain.
