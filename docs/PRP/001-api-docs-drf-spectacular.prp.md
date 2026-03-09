# PRP: Add FastAPI-like API Documentation with drf-spectacular

## Goal

Add FastAPI-like interactive API documentation to this Django REST Framework project using `drf-spectacular`, with a minimal, production-appropriate setup that fits the current project structure and conventions.

## Why

The API currently exposes JSON endpoints, but it lacks a discoverable, interactive documentation interface similar to FastAPI’s Swagger/OpenAPI experience.

This feature should provide:

- a machine-readable OpenAPI schema
- a Swagger UI for interactive endpoint exploration
- a Redoc UI for readable reference documentation

The implementation must remain small, idiomatic, and easy to maintain.

This task follows the Standard Feature pipeline: architect → builder → tester → doc-sync.

## Requirements

- Use `drf-spectacular` as the schema generator
- Decide whether to use `drf-spectacular[sidecar]` (bundles UI assets locally) or the default CDN-based approach, and document the choice
- Add an OpenAPI schema endpoint
- Add a Swagger UI endpoint
- Add a Redoc endpoint
- Configure `SPECTACULAR_SETTINGS` with project metadata: `TITLE`, `DESCRIPTION`, `VERSION`
- Inspect the current DRF authentication/permission setup
- If the project currently exposes API endpoints without custom authentication restrictions, keep docs endpoints accessible without auth
- If authentication is already configured, align docs exposure with current project behavior rather than introducing a new auth model
- Keep implementation minimal and production-appropriate
- Write tests first
- Do not continue until tests pass
- Update `docs/API.md`
- Update `docs/README.md`
- Analyze the existing project structure first and follow current conventions

## Non-Goals

- No custom branded API portal
- No unnecessary schema customization unless required by the existing API
- No large refactor of views/serializers unless needed for schema correctness
- No new frontend project
- No permission model redesign

## Expected Deliverables

### Code changes
- Add and configure `drf-spectacular`
- Register schema generation in DRF settings
- Configure `SPECTACULAR_SETTINGS` with project metadata (`TITLE`, `DESCRIPTION`, `VERSION`)
- Add URL routes for:
  - OpenAPI schema
  - Swagger UI
  - Redoc

### Tests
Add tests that verify at minimum:

- schema endpoint responds successfully
- Swagger UI endpoint responds successfully
- Redoc endpoint responds successfully
- schema output includes at least the existing API paths
- generated schema can be validated successfully using the chosen drf-spectacular/OpenAPI validation approach, if this can be added without unnecessary tooling complexity

### Documentation
Update:

- `docs/API.md`
- `docs/README.md`

to include:

- package choice
- endpoint URLs
- how to access docs locally
- any auth notes
- any production exposure notes if relevant

## Implementation Constraints

- Follow existing project layout and naming conventions
- Keep settings changes minimal and explicit
- Prefer defaults from `drf-spectacular` unless customization is clearly needed
- Do not introduce additional schema/doc libraries
- Do not expose more than necessary
- Keep the implementation easy to review

## Suggested Technical Direction

### Recommended package
- `drf-spectacular`

### Likely implementation areas
Depending on current structure, expect changes in:

- Python dependency file(s)
- `config/settings.py`
- `config/urls.py`
- test modules related to API/configuration/docs
- `docs/API.md`
- `docs/README.md`

### Likely routes
Use clear conventional routes such as:

- `/api/schema/`
- `/api/docs/`
- `/api/redoc/`

If the project already namespaces all API-related routes under a versioned prefix, follow the existing convention unless there is a strong reason not to.
Document the chosen route strategy.

### Authentication
The API currently has no custom authentication configured (DRF defaults only, no permission classes). Docs endpoints should be accessible without auth. If authentication is added later, revisit docs auth configuration.

## Required Analysis Before Coding

Before making changes, analyze:

1. how DRF is currently configured
2. where project-wide URLs are defined
3. what authentication classes are currently used
4. whether the project already has an `/api/` prefix convention
5. how tests are currently organized
6. which dependency file should be updated
7. whether docs currently describe API usage and where this feature best fits

## Execution Rules

Rules:
- Analyze the project structure first and follow existing conventions
- Inspect current DRF settings, URL structure, dependency management, test layout, and authentication setup before changing anything
- Use drf-spectacular
- Decide and document whether to use sidecar assets or CDN assets
- Add OpenAPI schema endpoint
- Add Swagger UI endpoint
- Add Redoc endpoint
- Configure SPECTACULAR_SETTINGS with minimal project metadata
- Write tests first
- Do not continue until tests pass
- Update docs/API.md and docs/README.md after implementation is complete
- Avoid unnecessary refactors

## Acceptance Criteria

This PRP is complete when all of the following are true:

- `drf-spectacular` is installed and configured as the project’s schema generator
- an OpenAPI schema endpoint exists and returns success
- a Swagger UI endpoint exists and returns success
- a Redoc endpoint exists and returns success
- `SPECTACULAR_SETTINGS` includes project metadata (title, description, version)
- docs endpoints are accessible without authentication
- tests were written first and pass successfully
- `docs/API.md` is updated
- `docs/README.md` is updated
- implementation remains minimal and aligned with current project conventions

## Execution Prompt

```text
Implement PRP 001.
