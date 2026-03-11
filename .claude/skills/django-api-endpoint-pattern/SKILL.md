---
name: django-api-endpoint-pattern
description: Use when adding, modifying, or reviewing exposed Django REST Framework API endpoints in this project, including serializers, viewsets, routers, pagination, filtering, and drf-spectacular schema behavior. Do not use for documentation-only changes, test-only changes with no endpoint design impact, frontend work, or pure domain/service changes that do not affect the API contract.
---

# Django API Endpoint Pattern

## Purpose

Use this skill whenever working on exposed API endpoints in the Django Invoice API project.

This skill exists to keep endpoint structure, naming, pagination, filtering, schema generation, and layering consistent across all apps.

Use `docs/API.md` as the canonical source of truth for API conventions. This skill translates those conventions into a repeatable implementation workflow.

---

## Source of Truth

Before making API changes:

- read `docs/API.md`
- inspect similar endpoints in the same app
- inspect at least one similar endpoint in another app when consistency matters across apps

If code and docs disagree, do not silently invent a third pattern. Prefer aligning with the intended project convention and update `docs/API.md` if needed.

---

## When to Use

Use this skill when the task involves any of the following:

- adding a new exposed API endpoint
- modifying an existing exposed API endpoint
- adding or changing a serializer used by an exposed endpoint
- adding or changing a viewset or API view
- registering or changing router URLs
- adding pagination to a list endpoint
- adding `django-filter` support to an endpoint
- improving `drf-spectacular` schema generation for an endpoint
- reviewing endpoint consistency across apps
- refactoring endpoint code while preserving API behavior

---

## When Not to Use

Do not use this skill for:

- documentation-only updates
- test-only updates with no endpoint design impact
- frontend work
- pure model changes with no API impact
- pure service-layer changes with no API contract change
- internal domain or ingestion logic that does not expose or modify an API endpoint
- general architecture discussions that do not yet involve endpoint implementation or review

---

## Core Rules

- Follow `docs/API.md` as the source of truth.
- Use Django REST Framework (`rest_framework`) conventions.
- Prefer `ModelViewSet` or `ReadOnlyModelViewSet` plus routers for standard model-backed resources.
- Every exposed model must have a serializer and endpoint.
- Not every serializer needs its own endpoint.
- All list endpoints must be paginated unless there is a deliberate documented exception.
- Use `django-filter` when filtering is meaningful.
- Keep business logic in services, not in views.
- Ensure endpoints work correctly with `drf-spectacular`.
- Use explicit `@extend_schema` or `@extend_schema_view` for custom endpoints or when the generated schema is unclear.
- Keep endpoint style strict and consistent across apps.
- Follow the canonical API module layout used in the project.
- Place endpoint-related code in the API package using the following structure:

apps/<app>/api/
├── serializers.py
├── views.py
├── urls.py
├── filters.py
└── schema.py

- Do not invent new file structures for API code inside different apps.
- Keep serializers, views, filters, and schema annotations separated according to this structure.

---

## First Decision

Before making changes, classify the task as one of these:

1. Standard CRUD resource
2. Read-only resource
3. Workflow or custom endpoint
4. Review or refactor of an existing endpoint
5. Schema improvement only

Then apply the matching pattern below.

Do not mix patterns unnecessarily.

---

## Pattern A: Standard CRUD Resource

Use this pattern when the endpoint is a normal model-backed resource that fits CRUD semantics.

### Preferred structure

- `ModelSerializer`
- `ModelViewSet`
- router registration
- paginated list action
- `filterset_class` when filtering is meaningful

### Steps

1. Inspect similar CRUD resources in the same app.
2. Inspect at least one similar resource in another app if cross-app consistency matters.
3. Add or update the serializer.
4. Add or update the `ModelViewSet`.
5. Register the endpoint using router-based URLs.
6. Ensure the URL uses plural kebab-case naming.
7. Ensure list responses are paginated.
8. Add `filterset_class` if filtering is meaningful.
9. Keep domain-heavy logic out of the view and in services.
10. Add or update tests.
11. Update `docs/API.md` only if a new endpoint convention was introduced.

### Default choices

- prefer `ModelSerializer`
- prefer `ModelViewSet`
- prefer router registration over manual CRUD URL definitions

---

## Pattern B: Read-Only Resource

Use this pattern when the resource is exposed for reading but should not support create, update, or delete operations.

### Preferred structure

- serializer
- `ReadOnlyModelViewSet`
- router registration
- paginated list action
- filtering when meaningful

### Steps

1. Confirm the resource should truly be read-only.
2. Add or update the serializer.
3. Add or update the `ReadOnlyModelViewSet`.
4. Register the endpoint with a router.
5. Ensure the URL uses plural kebab-case naming.
6. Ensure the list action is paginated.
7. Add `filterset_class` if filtering is meaningful.
8. Add or update tests for list and detail behavior.
9. Improve schema output if auto-generated docs are unclear.

### Avoid

- exposing write operations accidentally
- switching to `APIView` unless CRUD-style read-only behavior does not fit

---

## Pattern C: Workflow or Custom Endpoint

Use this pattern when standard CRUD does not fit the domain.

Typical examples:

- ingestion workflows
- invoice generation workflows
- custom reporting endpoints
- domain actions with custom request or response shapes
- operations scoped under a parent resource

### Preferred structure

- explicit custom view or custom action
- request serializer when needed
- response serializer when needed
- service-layer orchestration
- explicit schema annotations when behavior is not obvious

### Steps

1. Confirm that standard CRUD does not fit the endpoint.
2. Define the endpoint purpose clearly.
3. Choose the smallest clear view pattern that fits the behavior.
4. Define request and response serializers when appropriate.
5. Keep orchestration in the view and domain rules in services.
6. Use explicit `@extend_schema` or `@extend_schema_view` when request body, response shape, or query params are not obvious.
7. Keep URL naming and path structure consistent with the rest of the API.
8. Add or update tests for success, validation, permissions, and domain-specific failures.
9. Update `docs/API.md` if this introduces a new allowed workflow pattern.

### Important rule

Do not use a custom endpoint just because it feels quicker than following the standard CRUD pattern.

---

## Pattern D: Review or Refactor of an Existing Endpoint

Use this when cleaning up or standardizing an endpoint without intentionally changing the API contract.

### Goals

- preserve externally visible behavior unless the task explicitly changes it
- improve consistency with project conventions
- reduce complexity
- improve schema clarity
- improve filtering or pagination consistency if missing

### Steps

1. Identify the current public API contract.
2. Preserve URL shape, request semantics, and response semantics unless a change is intentional.
3. Reduce inconsistency with `docs/API.md`.
4. Move heavy business logic out of views if possible.
5. Add missing pagination or filtering if required by project convention and safe to introduce.
6. Add missing schema annotations where needed.
7. Expand tests to protect current behavior before refactoring further.

### Avoid

- accidental breaking API changes
- changing endpoint style just because another style is preferred now
- undocumented response shape changes

---

## Pattern E: Schema Improvement Only

Use this when the endpoint behavior is staying the same but the OpenAPI schema or interactive docs need improvement.

### Typical cases

- missing request schema
- unclear response schema
- undocumented query parameters
- poor summaries or descriptions
- custom endpoints not represented well in Swagger or Redoc

### Steps

1. Confirm the endpoint behavior is not changing.
2. Improve `drf-spectacular` compatibility without changing API semantics unnecessarily.
3. Add `@extend_schema` or `@extend_schema_view` where useful.
4. Document custom parameters, request bodies, responses, and error cases when needed.
5. Verify the generated schema is clearer after the change.

### Avoid

- changing endpoint logic during a documentation-only improvement unless required and explicit

---

## URL and Naming Rules

- Use plural kebab-case resource names in URLs.
- Prefer router registration for standard resources.
- Use explicit paths only when the endpoint is workflow-oriented or otherwise non-standard.
- Use nested-looking paths only when there is a genuine parent-child or scoped domain relationship.
- Keep URL style consistent across apps.

### Good examples

- `/api/v1/billing-accounts/`
- `/api/v1/price-lists/`
- `/api/v1/storage-hotels/`
- `/api/v1/storage-hotels/{id}/quota-history/`

### Avoid

- singular resource names
- snake_case URL segments
- camelCase URL segments
- deeply nested URLs without strong domain justification

---

## Serializer Rules

- Prefer `ModelSerializer` for standard model-backed resources.
- Use explicit serializer names.
- Separate list, detail, create, update, input, or output serializers when doing so improves clarity.
- Keep serializer responsibilities focused on validation and representation.
- Do not move domain-heavy workflows into serializers.

### Naming examples

- `BillingAccountSerializer`
- `BillingAccountListSerializer`
- `BillingAccountDetailSerializer`
- `InvoiceCreateSerializer`
- `QuotaIngestionSerializer`

---

## View Rules

### Default view choices

- `ReadOnlyModelViewSet` for read-only resources
- `ModelViewSet` for standard CRUD resources

### Avoid by default

- `APIView` for ordinary CRUD resources
- manual CRUD URL definitions when router registration fits
- large view methods with embedded business logic
- custom endpoint patterns when standard DRF patterns already fit

### View responsibility

Views should mainly orchestrate:

- request parsing
- serializer selection
- permissions
- calling services
- returning responses

Views should not become the main home for business logic.

---

## Service Layer Rule

Preferred flow:

`view -> serializer -> service -> model/query layer`

Put domain-heavy logic in services, especially for:

- invoice generation
- billing calculations
- ingestion workflows
- reconciliation
- multi-step operations
- business rules spanning several models

Serializer-level validation is fine. Domain-heavy workflows should not live in serializers or views.

---

## Pagination Rules

All list endpoints must be paginated unless there is a deliberate documented exception.

Expected default style:

- `PageNumberPagination`
- project-level default pagination class
- bounded `page_size_query_param`

When reviewing an endpoint:

- verify that list responses are paginated
- do not silently leave a list endpoint unpaginated because an older endpoint happened to do so
- only allow non-paginated lists when intentionally documented and clearly bounded

---

## Filtering Rules

Use `django-filter` when filtering is meaningful.

When filtering is meaningful:

- define `filterset_class`
- prefer explicit filter definitions
- avoid ad hoc query parameter parsing in the view unless there is a strong reason

Common useful filter categories:

- billing account
- status
- period or date fields
- related object identifiers
- active or inactive state

Do not force filtering onto endpoints where it adds no value.

---

## Response Rules

- Use standard DRF response shapes.
- Do not invent a custom top-level response envelope.
- Return resource objects directly for standard object responses.
- Use standard DRF paginated list responses for collections.
- Keep field names explicit and aligned with domain terminology.

Prefer stable project terminology such as:

- `billing_account`
- `storage_hotel`
- `price_list`
- `invoice`

---

## Error Rules

Errors must be predictable and useful.

### General expectations

- return JSON only
- use clear messages
- include field-level details when relevant
- include stable codes when possible
- include domain context only when it materially helps the caller

### Validation errors

Use normal DRF validation behavior for standard validation failures.

### Domain errors

For domain-specific failures, return structured responses with consistent meaning.

Do not invent a different ad hoc error format per endpoint.

---

## drf-spectacular Rules

- Ensure the chosen DRF view or viewset integrates cleanly with schema generation.
- Standard CRUD endpoints may rely on automatic schema generation when the output is clear and correct.
- Custom endpoints must use explicit schema annotations when request bodies, responses, or query parameters are not obvious.
- Improve schema quality whenever auto-generated output is unclear.

Typical tools:

- `@extend_schema`
- `@extend_schema_view`

### Required mindset

Do not assume that auto-generated schema quality is good enough. Check whether the docs are actually clear.

### @extend_schema placement convention

Place `@extend_schema` decorators **inline on view methods**, not centralized in `schema.py`.

Import:

```python
from drf_spectacular.utils import extend_schema, OpenApiResponse
```

Example for an `APIView` method:

```python
class GenerateInvoiceView(APIView):
    @extend_schema(
        request=GenerateInvoiceSerializer,
        responses={
            201: InvoiceSerializer,
            422: OpenApiResponse(description="Missing quota data or generation error"),
        },
    )
    def post(self, request):
        ...
```

Example for a `ListAPIView` (override `get` only when custom annotation is needed):

```python
class InvoiceDailyBreakdownView(ListAPIView):
    @extend_schema(responses={200: InvoiceDailyCostSerializer(many=True)})
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)
```

`schema.py` is reserved for reusable schema components that would otherwise be duplicated across many views. Do not put per-endpoint `@extend_schema` calls there.

---

## Testing Rules

All new or modified endpoints should be covered by tests.

Minimum expectations:

- success path
- pagination behavior for list endpoints
- filtering behavior when present
- validation failures
- permission or authentication behavior where applicable
- relevant domain-specific failures

When possible:

- write tests before implementation
- do not continue until tests pass

For refactors:

- protect existing behavior with tests before changing structure

---

## Endpoint Review Checklist

Before finalizing endpoint work, verify:

- Is this the correct endpoint classification?
- Does the URL use plural kebab-case where appropriate?
- Is the endpoint registered consistently with the rest of the app?
- Does every exposed model involved have a serializer and endpoint?
- Is the list action paginated?
- Is filtering added when it is meaningful?
- Is business logic kept out of the view?
- Is schema generation clear in `drf-spectacular`?
- Are custom endpoints explicitly annotated when needed?
- Are tests present for success, validation, pagination, filtering, permissions, and relevant failure paths?
- Does the endpoint match the style used elsewhere in the project?
- If a new pattern was introduced, was `docs/API.md` updated?

---

## Anti-Patterns

Do not:

- create a new endpoint style without strong reason
- add unpaginated list endpoints by default
- put complex business logic into views
- put domain-heavy workflows into serializers
- invent custom response envelopes
- manually parse filter parameters where `django-filter` should be used
- expose inconsistent URL naming across apps
- silently change the API contract during cleanup work
- leave custom endpoints undocumented in schema
- duplicate large chunks of `docs/API.md` inside implementation code

---

## Output Expectation

When implementing or reviewing endpoint changes, produce code that:

- fits the existing project layout
- follows `docs/API.md`
- stays consistent across apps
- uses minimal, production-ready dependencies
- is explicit and easy to reason about
- preserves API consistency and schema quality
