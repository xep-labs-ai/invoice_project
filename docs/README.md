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
