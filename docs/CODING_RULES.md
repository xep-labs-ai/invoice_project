
# CODING_RULES.md

This document defines **architecture and coding guardrails** for this project.

Claude (and all contributors) must follow these rules to keep the codebase
consistent, maintainable, and safe for a financial billing system.

These rules complement:

- `CLAUDE.md`
- `docs/ARCHITECTURE.md`
- `docs/DATA_MODEL.md`
- `docs/BILLING_ALGORITHM.md`

If a change conflicts with these rules, **stop and ask for clarification**.

---

# Core Philosophy

This project is a **financial system**.

Key priorities:

1. **Correctness over cleverness**
2. **Reproducibility**
3. **Auditability**
4. **Clear domain modeling**
5. **Predictable architecture**

Never optimize prematurely if it risks correctness.

---

# Project Architecture

The system is a **modular monolith**.

Primary apps:

```
apps/billing
apps/ingest
```

Responsibilities:

billing:
- domain models
- pricing logic
- billing algorithms
- invoice lifecycle

ingest:
- quota ingestion API
- ingestion validation
- ingestion audit logging

No other apps should contain billing logic.

---

# Model Rules

## Base Models

Mutable models must inherit from:

```
TimestampedModel
```

Fields:

```
created_at
updated_at
```

Insert-only / immutable models must inherit from:

```
CreatedAtModel
```

Fields:

```
created_at
```

Use `CreatedAtModel` for: StorageHotelDailyQuota, QuotaIngestionEvent, InvoiceLine, InvoiceDailyCost, ResourcePrice.

---

## ResourceModel

All billable resources inherit from:

```
ResourceModel
```

Fields:

```
billing_account
name
status
```

Status lifecycle:

```
UNASSIGNED
ACTIVE
RETIRED
```

A resource is billable only when:

```
status == ACTIVE
AND billing_account IS NOT NULL
```

---

# Django Layering Rules

Keep the following layers clean.

## Models

Models contain:

- persistence fields
- database constraints
- simple helpers

Models must **not** contain:

- billing workflows
- invoice generation logic
- heavy business rules

---

## Services

Business logic belongs in **service modules**.

Example:

```
apps/billing/services/
```

Examples of service functions:

```
generate_invoice()
recalculate_invoice()
finalize_invoice()
ingest_storage_quota()
```

Services may:

- read/write multiple models
- enforce domain rules
- run inside transactions

---

## Serializers

Serializers are responsible for:

- input validation
- output formatting

Serializers must **not**:

- run billing algorithms
- generate invoices
- perform multi-model workflows

---

## Views

Views should only:

- receive requests
- validate inputs
- call services
- return responses

Views must remain **thin**.

---

# Financial Safety Rules

Financial calculations must follow strict rules.

### Always use Decimal

Never use:

```
float
```

Always use:

```
Decimal
```

---

### Never Round Early

Rounding should occur **only at final output stages**.

Internal calculations must keep full precision.

---

### Finalized Invoices Are Immutable

Claude must **never modify**:

- finalized invoices
- invoice lines
- daily cost breakdowns

Only **draft invoices** may be recalculated.

---

# Pricing Rules

Prices are **effective-dated**.

Never modify existing pricing rows.

Instead:

- insert a new row
- define new effective dates

This preserves billing history.

---

# Migration Safety

Claude must **never**:

- delete migrations
- rewrite applied migrations
- manually modify migration history

Safe operations:

```
python manage.py makemigrations
python manage.py migrate
```

---

# Testing Rules

All new behavior requires tests.

Preferred test framework:

```
pytest
pytest-django
```

Preferred workflow:

1. write tests
2. run tests
3. implement code
4. run tests again
5. ensure everything passes

Claude must not proceed while tests fail.

---

# API Design Rules

Use **Django REST Framework**.

Guidelines:

- CRUD endpoints → ViewSets
- workflows → APIViews or service endpoints

Endpoints must:

- return JSON
- use predictable naming
- follow REST conventions

---

# Naming Conventions

Use domain language consistently.

Examples:

Correct:

```
BillingAccount
StorageHotel
Invoice
ResourcePrice
```

Avoid generic names like:

```
Thing
Object
Item
```

---

# Performance Rules

Target scale:

```
~10,000 resources
```

Invoice generation must:

- batch processing
- avoid loading large datasets into memory
- rely on indexed queries

---

# Logging

Important operations should be logged.

Examples:

- invoice generation
- invoice finalization
- quota ingestion

Logs must not contain sensitive data.

---

# Dependency Rules

Claude may install development dependencies when needed.

Preferred tools:

```
uv
pytest
ruff
mypy
```

Avoid adding heavy dependencies without justification.

---

# Documentation Discipline

When code behavior changes, update:

```
docs/API.md
docs/BILLING_ALGORITHM.md
docs/DATA_MODEL.md
```

Documentation must remain synchronized with the codebase.

---

# Commit Discipline

Changes should be:

- small
- focused
- well explained

Avoid mixing unrelated changes.

---

# When Claude Should Stop and Ask

Claude should stop and ask if:

- architecture conflicts with documentation
- financial rules become ambiguous
- migrations could destroy data
- secrets or credentials are required

Otherwise Claude should continue implementation.

---

# Golden Rule

When unsure:

**Prefer correctness, clarity, and safety over speed.**
