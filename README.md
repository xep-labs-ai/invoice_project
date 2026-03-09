# Documentation Index

This directory contains the project documentation for the invoice and billing system.

It is the primary documentation entry point for both humans and Claude Code.

The documents in this directory define the project architecture, domain rules, billing behavior, API expectations, testing strategy, and development workflow.

---

# Documentation Map

## Core Source-of-Truth Documents

These documents define the core project behavior and should be treated as authoritative when implementing or reviewing code:

- `docs/PRP/000-initial.prp.md`
- `docs/ARCHITECTURE.md`
- `docs/DATA_MODEL.md`
- `docs/BILLING_ALGORITHM.md`
- `docs/API.md`
- `docs/INVOICE_WORKFLOW.md`
- `docs/TESTING_STRATEGY.md`
- `docs/CODING_RULES.md`

## Supporting Documents

These documents provide additional guidance but are not the primary domain source of truth:

- `docs/DEVELOPMENT_ENVIRONMENT.md`
- `docs/DEVELOPER_TOOLING.md`
- `docs/FRONTEND_PLAN.md`

Note: For interactive API exploration, see the **API Documentation Endpoints** section in `docs/API.md` for access to Swagger UI, Redoc, and the OpenAPI schema (available at `/api/docs/`, `/api/redoc/`, and `/api/schema/` respectively).

## Invoice Test Reference Documents

These documents help define and validate invoice test scenarios:

- `docs/INVOICE_TOTAL_TEST_TEMPLATE.md`
- `docs/INVOICE_TOTAL_TESTS_STORAGE_HOTEL.md`
- `docs/INVOICE_TOTAL_TESTS_VIRTUAL_MACHINE.md`

## Session Notes

This document may be used to record important implementation decisions during long development sessions:

- `docs/SESSION_DECISIONS.md`

---

# Suggested Reading Order

For a new contributor or a fresh Claude session, use this reading order:

1. `docs/PRP/000-initial.prp.md`
2. `docs/ARCHITECTURE.md`
3. `docs/DATA_MODEL.md`
4. `docs/BILLING_ALGORITHM.md`
5. `docs/API.md`
6. `docs/INVOICE_WORKFLOW.md`
7. `docs/TESTING_STRATEGY.md`
8. `docs/CODING_RULES.md`

Then consult supporting documents as needed:

- `docs/DEVELOPMENT_ENVIRONMENT.md`
- `docs/DEVELOPER_TOOLING.md`
- `docs/FRONTEND_PLAN.md`

---

# Task-Oriented Reading Guide

## For architecture or design work

Read:

- `docs/ARCHITECTURE.md`
- `docs/DATA_MODEL.md`
- `docs/CODING_RULES.md`

## For billing logic changes

Read:

- `docs/BILLING_ALGORITHM.md`
- `docs/DATA_MODEL.md`
- `docs/INVOICE_WORKFLOW.md`

Also review invoice test reference documents if totals or billing edge cases are affected.

## For API changes

Read:

- `docs/API.md`
- `docs/ARCHITECTURE.md`
- `docs/DATA_MODEL.md`

## For invoice workflow changes

Read:

- `docs/INVOICE_WORKFLOW.md`
- `docs/BILLING_ALGORITHM.md`
- `docs/DATA_MODEL.md`

## For test design

Read:

- `docs/TESTING_STRATEGY.md`
- `docs/INVOICE_TOTAL_TEST_TEMPLATE.md`
- relevant invoice total test documents

## For local development setup

Read:

- `docs/DEVELOPMENT_ENVIRONMENT.md`
- `docs/DEVELOPER_TOOLING.md`

---

# Quick Start

## Prerequisites

- Python 3.12+
- PostgreSQL
- [uv](https://docs.astral.sh/uv/) (recommended package manager)

## 1. Clone and install dependencies

```bash
git clone <repository-url>
cd invoice_project
uv venv
source .venv/bin/activate
uv pip install -e .
```

## 2. Configure the database

Create a PostgreSQL database and user:

```bash
sudo -u postgres psql -c "CREATE USER njord WITH PASSWORD 'django';"
sudo -u postgres psql -c "CREATE DATABASE njord OWNER njord;"
```

Or set environment variables to use a different database:

```bash
export POSTGRES_DB=njord
export POSTGRES_USER=njord
export POSTGRES_PASSWORD=django
export POSTGRES_HOST=127.0.0.1
export POSTGRES_PORT=5432
```

## 3. Run migrations

```bash
python manage.py migrate
```

## 4. Start the development server

```bash
python manage.py runserver
```

The API is available at `http://localhost:8000/api/v1/`.

Interactive API documentation:

- Swagger UI: `http://localhost:8000/api/docs/`
- Redoc: `http://localhost:8000/api/redoc/`
- OpenAPI schema: `http://localhost:8000/api/schema/`

## 5. Run tests

```bash
pytest
```

## Production notes

- Set `DJANGO_SECRET_KEY` to a secure value
- Set `DJANGO_DEBUG=false`
- Configure `ALLOWED_HOSTS` appropriately
- Run `python manage.py collectstatic` to serve static assets (including API docs UI)

---

# Purpose

These documents exist to make implementation more consistent by defining:

- domain language
- architecture boundaries
- resource lifecycle
- billing math
- data model
- API contracts
- invoice workflow
- testing expectations
- coding constraints
- development workflow

If implementation conflicts with the source-of-truth documents, clarify the conflict before proceeding.

