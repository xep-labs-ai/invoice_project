# Development Environment

This document describes the development environment expected by Claude.

---

# Operating System

Ubuntu Server 24.x

---

# Python

Python 3.12+

Preferred package manager:

uv

Typical workflow:

uv venv
uv pip install -r requirements.txt
uv run pytest

---

# PostgreSQL

Environment variables:

POSTGRES_DB=njord
POSTGRES_USER=njord
POSTGRES_PASSWORD=django
POSTGRES_HOST=127.0.0.1
POSTGRES_PORT=5432

Typical connection:

postgresql://njord:django@127.0.0.1:5432/njord

Claude may assume PostgreSQL is running locally.

---

# Allowed Dependency Installation

Claude may install development dependencies required for:

- running tests
- linting
- formatting
- type checking

Preferred order:

1. uv
2. pip
3. apt

Examples:

uv pip install pytest pytest-django pytest-cov  
uv pip install ruff  
uv pip install mypy
