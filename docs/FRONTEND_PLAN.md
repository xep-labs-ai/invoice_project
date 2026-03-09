# Frontend Plan

## Purpose

This document defines the initial frontend strategy for the billing system.

The backend is a Django REST API (DRF) that manages billing accounts, resources, pricing, and invoices. The frontend must provide an internal operations UI that scales as new resource types are added.

---

## Core Problem

The system has a **polymorphic resource model**. Every resource type (StorageHotel, VirtualMachine, CPUAllocation, etc.) shares common patterns (billing account, status, pricing) but has unique fields and ingestion schemas.

The frontend must handle two distinct concerns:

1. **CRUD operations** — billing accounts, resources, price lists (table and form heavy)
2. **Workflow operations** — invoice generate, recalculate, finalize, daily breakdown auditing (state machines, drill-downs)

---

## Chosen Approach: Django Templates + HTMX + Alpine.js

Server-driven UI. Django renders HTML, HTMX handles dynamic interactions, Alpine.js handles small client-side state.

### Why This Approach

- Team is Django-centric — no separate frontend skill requirement
- Single deployment artifact — no CORS, no API client layer, no frontend build pipeline
- Resource type polymorphism solved natively with template inheritance
- Fastest path to a working internal UI
- Invoice workflow maps well to HTMX partial swaps
- Can extract to SPA later if UI demands outgrow server rendering

### Stack

- Django templates (Jinja2 or DTL)
- HTMX for dynamic interactions (partial updates, form submissions without full reloads)
- Alpine.js for client-side state (dropdowns, modals, tabs, toggles)
- Tailwind CSS for styling
- daisyUI or Flowbite for pre-built component classes (optional)

---

## Template Architecture

### Layout

```text
templates/
  base.html                          ← shell: nav, sidebar, content block
  components/
    _pagination.html                 ← shared pagination partial
    _status_badge.html               ← resource status badge
    _table_header.html               ← sortable table header
    _flash_message.html              ← success/error notifications
  billing/
    billing_account/
      list.html
      detail.html
      _form.html
    resources/
      _base_resource_list.html       ← shared resource table layout
      _base_resource_detail.html     ← shared resource detail layout
      storage_hotel/
        _list_row.html               ← resource-specific columns
        _detail_fields.html          ← resource-specific fields
        _form_fields.html            ← resource-specific form inputs
      virtual_machine/               ← future: same pattern
        _list_row.html
        _detail_fields.html
        _form_fields.html
    pricing/
      price_list/
        list.html
        detail.html                  ← includes resource prices table
      _resource_price_row.html
      _resource_price_form.html
    invoices/
      list.html
      detail.html                    ← invoice summary + line items
      _daily_breakdown.html          ← lazy-loaded via HTMX
      _generate_form.html
      _status_actions.html           ← recalculate/finalize buttons
  ingest/
    _quota_form.html
    _quota_history.html
```

### Adding a New Resource Type

When a new resource (e.g. VirtualMachine) is added:

1. Create `templates/billing/resources/virtual_machine/` with three partials
2. Register the resource in a template context processor or inclusion tag
3. No JavaScript changes needed
4. No build step needed

---

## Key UI Patterns

### HTMX Patterns

**Invoice finalization** — POST and swap status in-place:

```html
<button hx-post="/invoices/{{ invoice.id }}/finalize/"
        hx-target="#invoice-status"
        hx-swap="outerHTML"
        hx-confirm="Finalize this invoice? This cannot be undone.">
  Finalize
</button>
```

**Daily breakdown** — lazy load on demand:

```html
<div hx-get="/invoices/{{ invoice.id }}/daily-breakdown/"
     hx-trigger="revealed"
     hx-swap="innerHTML">
  Loading breakdown...
</div>
```

**Resource list filtering** — filter without full page reload:

```html
<select hx-get="/billing/resources/storage-hotels/"
        hx-target="#resource-table"
        hx-trigger="change"
        name="status">
  <option value="">All</option>
  <option value="active">Active</option>
  <option value="retired">Retired</option>
</select>
```

### Alpine.js Patterns

**Confirmation modals, tabs, dropdown menus** — small client-side state that does not need a server round-trip.

---

## View Layer

The frontend views are **separate from the DRF API views**. The API remains unchanged.

```text
apps/
  billing/
    views/                           ← template-rendering views (new)
      billing_account_views.py
      resource_views.py
      invoice_views.py
      pricing_views.py
    api/                             ← DRF API views (existing, unchanged)
```

Frontend views:

- Render full pages for initial loads
- Return HTML partials for HTMX requests
- Can reuse existing service layer (generate_invoice, finalize_invoice, etc.)
- Can reuse existing model querysets and filters

Detection pattern for HTMX partial responses:

```python
def invoice_detail(request, pk):
    invoice = get_object_or_404(Invoice, pk=pk)
    template = "billing/invoices/detail.html"
    if request.headers.get("HX-Request"):
        template = "billing/invoices/_detail_partial.html"
    return render(request, template, {"invoice": invoice})
```

---

## URL Structure

```text
/                                    → dashboard (overview)
/billing-accounts/                   → list
/billing-accounts/{id}/              → detail
/resources/storage-hotels/           → list
/resources/storage-hotels/{id}/      → detail
/resources/virtual-machines/         → list (future)
/price-lists/                        → list
/price-lists/{id}/                   → detail + resource prices
/invoices/                           → list (filterable by account, status, period)
/invoices/{id}/                      → detail + line items + lazy breakdown
/invoices/generate/                  → generate form
```

The API remains at `/api/v1/` — the frontend lives at root paths.

---

## Dependencies

```text
django                               ← already installed
django-htmx                          ← HTMX middleware + helpers
tailwindcss                          ← via standalone CLI or node
alpine.js                            ← CDN or vendored
htmx                                 ← CDN or vendored
```

No Node.js build pipeline required if using Tailwind standalone CLI.

---

## Milestones

### F0 — Shell and Navigation

- base template with sidebar navigation
- Tailwind CSS setup (standalone CLI)
- HTMX and Alpine.js included
- Flash message component

### F1 — Billing Accounts and Resources

- Billing account list, detail, create, edit
- Storage hotel list, detail, create, edit
- Resource status badge component
- Filtering by status and billing account

### F2 — Pricing

- Price list list and detail
- Resource price table within price list detail
- Add resource price form (with overlap validation feedback)

### F3 — Invoices

- Invoice list with filters (account, status, period)
- Invoice detail with line items
- Daily breakdown lazy-loaded partial
- Generate invoice form (with force/autofill options)
- Recalculate and finalize actions (HTMX)

### F4 — Dashboard

- Overview page with key metrics
- Recent invoices
- Resource count by status

---

## Alternative Considered: React SPA with Component Registry

A standalone React app consuming the DRF API, using a registry pattern where each resource type declares its fields and the UI renders dynamically.

**Advantages over chosen approach**:

- Richer client-side interactivity (charts, drag-and-drop, real-time)
- Better suited for customer-facing portals
- Full control over UX independent of backend

**Why not chosen**:

- Requires separate build and deployment pipeline
- Requires frontend engineering skills beyond Django
- Slower to first working screen
- API client layer to maintain (or OpenAPI codegen)
- Overkill for an internal operations UI at this stage

**Migration path**: If the UI outgrows HTMX (e.g. customer-facing portal, heavy visualization), the existing DRF API is already SPA-ready. The React SPA can be built alongside without changing the backend.

---

## Alternative Considered: React Admin

Admin framework that maps directly to DRF endpoints with minimal configuration.

**Advantages over chosen approach**:

- Near-zero code for standard CRUD views
- Built-in pagination, filtering, sorting

**Why not chosen**:

- Opinionated — fights custom workflows (invoice lifecycle)
- Material UI styling hard to override
- Still requires React/Node toolchain
- Less flexible long-term than either other approach
