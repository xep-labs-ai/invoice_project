# Invoice Total Tests — VirtualMachine

> Resource-specific test scenarios for `VirtualMachine`.
> See [INVOICE_TOTAL_TEST_TEMPLATE.md](INVOICE_TOTAL_TEST_TEMPLATE.md) for the generic template, rounding chain, and shared helpers.

> **Note**: VirtualMachine is a future resource type. This document defines the expected test structure.
> The invoice separation model (whether VM and StorageHotel share an invoice or produce separate invoices)
> is a future design decision. For now, assume **separate invoices per resource type**.

---

## Pricing Model

VirtualMachine has **multiple billable components**, each with its own `ResourcePrice` type:

```text
VM_CPU  → price per vCPU per year (NOK/vCPU/year)
VM_RAM  → price per GB per year (NOK/GB/year)
VM_DISK → price per TB per year (NOK/TB/year)
```

Each component:
- Has its own effective-dated pricing rows
- Has its own discount threshold (design TBD)
- Produces its own `InvoiceLine`
- Has its own `InvoiceDailyCost` rows

## Unit Conversion (TBD)

```text
VM_CPU:  raw value = number of vCPUs (integer, no conversion needed)
VM_RAM:  raw value in MB → convert to GB (÷ 1,000 or ÷ 1,024 depending on unit convention)
VM_DISK: raw value in KB/KIB → convert to TB (same as StorageHotel)
```

The exact conversion constants should be defined when the model is implemented.

---

## Test Scenarios

### VM-1: Single VM, single day, all components

**Categories**: 1

```text
Scenario: VM-1 — One VM with CPU, RAM, and disk, one day
Period: [YYYY-MM-DD] to [YYYY-MM-DD]
Resource: vm-01

Component: VM_CPU
  vCPUs: 8
  Price: [X] NOK/vCPU/year, discount: [Y], threshold: [Z]

| Day  | Qty (raw) | Qty (unit) | Price  | Discount? | Formula               | Daily Cost |
|------|-----------|------------|--------|-----------|-----------------------|------------|
| D1   | 8         | 8 vCPU     | [X]    | [?]       | 8 × [X] / days_in_yr  | ...        |

Line CPU total (rounded): [value]

Component: VM_RAM
  RAM: 32,000 MB = 32 GB
  Price: [X] NOK/GB/year, discount: [Y], threshold: [Z]

| Day  | Qty (raw) | Qty (unit) | Price  | Discount? | Formula               | Daily Cost |
|------|-----------|------------|--------|-----------|-----------------------|------------|
| D1   | 32000     | 32 GB      | [X]    | [?]       | 32 × [X] / days_in_yr | ...        |

Line RAM total (rounded): [value]

Component: VM_DISK
  Disk: 2,000,000,000 KB = 2 TB
  Price: [X] NOK/TB/year, discount: [Y], threshold: [Z]

| Day  | Qty (raw)       | Qty (unit) | Price  | Discount? | Formula               | Daily Cost |
|------|-----------------|------------|--------|-----------|-----------------------|------------|
| D1   | 2,000,000,000   | 2 TB       | [X]    | [?]       | 2 × [X] / days_in_yr  | ...        |

Line DISK total (rounded): [value]

Invoice total: [CPU line] + [RAM line] + [DISK line]
```

---

### VM-2: Single VM, price change on one component

**Categories**: 2

```text
Scenario: VM-2 — CPU price changes mid-period, RAM and disk stay constant
Purpose: Verify that price resolution works independently per component

[Same table structure as VM-1, with CPU having two price periods]

Invoice total: [sum of 3 rounded line totals]
```

---

### VM-3: Multiple VMs on same account

**Categories**: 3

```text
Scenario: VM-3 — Two VMs with different specs
Purpose: Verify line-per-resource-per-component aggregation

VM-A: 4 vCPU, 16 GB RAM, 1 TB disk
VM-B: 16 vCPU, 64 GB RAM, 4 TB disk

Each VM × each component = 6 InvoiceLines
Invoice total = sum of 6 rounded line totals
```

---

### VM-4: VM big integration test

**Categories**: 2, 3, 7

```text
Scenario: VM-4 — Long period with component changes
Period: 2026-01-01 to 2026-06-01

Resource: vm-production-01
  CPU scales up from 4 → 8 → 16 vCPU over the period
  RAM scales up from 16 GB → 32 GB → 64 GB
  Disk stays constant at 2 TB
  CPU price changes at month boundaries
  RAM discount threshold crossed when scaling to 64 GB

[Detailed daily tables per component]

Invoice total: [sum of 3 rounded line totals]
```

---

## Pytest Code Examples

> To be filled in when the VirtualMachine model is implemented.
> Follow the same pattern as StorageHotel examples:
> - Verify all 3 layers (daily costs, line totals, invoice total)
> - Use `_db_round()` for daily cost assertions
> - Use `_money_round()` for line/invoice total assertions
> - Include invariant checks (sum of daily costs ≈ line total)
