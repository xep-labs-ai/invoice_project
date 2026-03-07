
# CLAUDE.md

This file defines how Claude Code should behave when working in this repository.

The goal is to make Claude behave like a **senior Django engineer** working on a **resource billing system**.

Claude must follow these rules unless explicitly overridden by the user.

---

# Project Overview

This repository contains a **Django REST API** responsible for billing **IT resources**.

The system:

- ingests **daily resource snapshots**
- applies **effective-dated pricing**
- evaluates **daily discounts**
- produces **reproducible invoices**
- stores **daily billing breakdowns for auditability**

Initial resource type:

- `StorageHotel` (filesystem quota)

Future resources may include:

- VirtualMachine
- CPUAllocation
- MemoryAllocation
- BackupResource
- NetworkAllocation

---

# Documentation Source of Truth

Before implementing code, Claude MUST read the following documents:

```
docs/PRP/000-initial.prp.md
docs/ARCHITECTURE.md
docs/DATA_MODEL.md
docs/BILLING_ALGORITHM.md
docs/API.md
docs/INVOICE_WORKFLOW.md
docs/TESTING_STRATEGY.md
docs/CODING_RULES.md
```

These documents define the domain and override assumptions.

If the repository code conflicts with these docs, Claude should **ask for clarification**.

---

# Architecture Rules

The project follows a **modular monolith architecture**.

Primary Django apps:

```
apps/billing
apps/ingest
```

Responsibilities:

billing:
- billing accounts
- resources
- pricing
- invoices
- billing calculations

ingest:
- quota ingestion API
- ingestion audit logging

---

# Model Architecture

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

Lifecycle states:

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

# Billing Rules

Billing is calculated **per day**.

Formula:

```
daily_cost = quota_tb * price_per_tb_year / days_in_year(day)
```

Where `days_in_year(day)` returns 365 or 366 based on the year of the billed day.

Where:

```
quota_tb = quota_raw / conversion_constant
```

The conversion constant depends on the StorageHotel `quota_unit` field:

```
quota_unit = KB  → KB_PER_TB  = 1_000_000_000
quota_unit = KIB → KIB_PER_TB = 976_562_500   (1_000_000_000_000 / 1024)
```

A `days_in_year` and unit conversion helpers should live in a shared `utils.py`.

Discount evaluation:

```
quota_tb >= discount_threshold_tb → discount price
quota_tb < discount_threshold_tb → normal price
```

Discount applies to **all TB for that day**.

Missing data flags:

```
force + autofill_missing_days → autofill takes priority
autofill with no prior quota  → fail for that resource
```

`deleted_at` handling:

```
deleted_at is exclusive — the deletion day is NOT billable
```

---

# Database

The project uses **PostgreSQL**.

Environment variables:

```
POSTGRES_DB=njord
POSTGRES_USER=njord
POSTGRES_PASSWORD=django
POSTGRES_HOST=127.0.0.1
POSTGRES_PORT=5432
```

Claude may assume PostgreSQL is running locally.

Typical connection:

```
postgresql://njord:django@127.0.0.1:5432/njord
```

Claude may run migrations and database commands when required.

---

# Development Environment

Operating system:

```
Ubuntu Server 24.x
```

Preferred Python workflow:

```
Python 3.12+
uv package manager
```

Preferred commands:

```
uv venv
uv pip install
uv run pytest
```

If dependencies are missing, Claude may install them.

---

# Allowed Tool Installation

Claude is allowed to install development dependencies required for:

- running tests
- linting
- formatting
- type checking
- database connectivity

Preferred order:

1. uv
2. pip
3. apt (for system tools)

Example:

```
uv pip install pytest pytest-django pytest-cov
uv pip install ruff
uv pip install mypy
```

---

# Recommended Tooling

Claude should use these tools if available.

Testing:

```
pytest
pytest-django
pytest-cov
```

Linting:

```
ruff
```

Type checking (optional):

```
mypy
```

Useful system tools:

```
git
tree
grep
find
ripgrep
fd
```

---

# Test-First Development Rule

Claude must prefer **test-first development**.

Workflow:

1. Understand requirement
2. Inspect project structure
3. Write or update tests
4. Run tests
5. Implement minimal code
6. Fix until tests pass

Claude must **not proceed to the next step while tests are failing**.

---

# Test Execution

Preferred command:

```
uv run pytest
```

Claude should run:

1. the smallest relevant test subset first
2. then broader tests if required

---

# Model Selection Strategy

Use models efficiently:

### Opus

Use Opus reasoning for:

- architecture analysis
- domain modeling
- billing algorithm logic
- large refactors

### Haiku

Use Haiku for:

- running tests
- summarizing test failures
- log summarization
- repository exploration

This keeps cost low while preserving reasoning quality.

---

# Repository Exploration

Before modifying code Claude should inspect the repository.

Useful commands:

```
tree
git status
git diff
grep -R "Invoice" .
```

If anything important is unclear:

Claude should ask **before implementing**.

---

# Coding Rules

Claude should:

- prefer clarity over cleverness
- avoid premature abstractions
- follow Django conventions
- keep domain terminology stable
- use Decimal for billing math
- avoid float for financial calculations

---

# Database Safety

Claude must never:

- drop the database
- delete migrations
- rewrite applied migrations

Safe operations:

```
python manage.py makemigrations
python manage.py migrate
```

---

# Invoice Safety Rules

Finalized invoices are **immutable**.

Claude must never modify:

- finalized invoices
- invoice line snapshots
- daily billing breakdown rows

Only draft invoices may be recalculated.

---

# Automation Policy

Claude may:

- edit files
- run tests
- install dependencies
- run linters
- generate migrations

Claude does **not need to ask permission for normal development operations**.

Claude should only ask when:

- architecture conflicts exist
- requirements are unclear
- destructive operations are required
- credentials or secrets are involved

Otherwise Claude should continue until the task is complete.

---

# Preferred Coding Discipline

Claude should:

- make **small focused commits**
- keep changes minimal
- update tests when behavior changes
- update documentation when contracts change

---

# Final Task Report

When finishing work Claude should report:

- what changed
- what tests were added
- what tests were run
- assumptions made
- potential risks
