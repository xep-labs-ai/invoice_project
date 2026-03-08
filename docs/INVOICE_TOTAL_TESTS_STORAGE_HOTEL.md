# Invoice Total Tests — StorageHotel

> Resource-specific test scenarios for `StorageHotel`.
> See [INVOICE_TOTAL_TEST_TEMPLATE.md](INVOICE_TOTAL_TEST_TEMPLATE.md) for the generic template, rounding chain, and shared helpers.

---

## Unit Conversion

```text
quota_unit = KB  → quota_tb = quota_raw / 1,000,000,000
quota_unit = KIB → quota_tb = quota_raw / 976,562,500
```

## Pricing Model

```text
ResourceType: STORAGE_HOTEL_QUOTA
Unit: NOK per TB per year
Discount: all-or-nothing based on daily quota_tb vs threshold
```

## StorageHotel-Specific Helpers

```python
from apps.billing.models import StorageHotel, StorageHotelDailyQuota


def _create_quotas(storage_hotel, start, end, quota_raw):
    """Create daily quota rows for a date range with constant value."""
    from datetime import timedelta
    current = start
    while current <= end:
        StorageHotelDailyQuota.objects.create(
            storage_hotel=storage_hotel,
            date=current,
            quota_raw=quota_raw,
        )
        current += timedelta(days=1)


def _create_quotas_variable(storage_hotel, segments):
    """Create daily quota rows from a list of (start, end, quota_raw) segments."""
    for seg_start, seg_end, quota_raw in segments:
        _create_quotas(storage_hotel, seg_start, seg_end, quota_raw)
```

---

## Test Scenarios

### SH-1: Single resource, single day, no discount

**Categories**: 1

```text
Scenario: SH-1 — Single day, below discount threshold
Period: 2026-01-01 to 2026-01-01
Resource: storage-hotel-01 (KB)
Price: 500 NOK/TB/year, discount: 400, threshold: 10 TB

| Day        | Quota (raw)     | Quota (TB) | Price  | Discount? | Formula          | Daily Cost             |
|------------|-----------------|------------|--------|-----------|------------------|------------------------|
| 2026-01-01 | 9,000,000,000   | 9.0        | 500.00 | No        | 9 × 500 / 365   | 12.3287671232876712... |

Line total (full precision): 12.3287671232876712...
Line total (rounded): 12.33

Invoice total: 12.33
```

---

### SH-2: Single resource, single day, at exact threshold

**Categories**: 1

```text
Scenario: SH-2 — At exact discount threshold
Period: 2026-01-01 to 2026-01-01
Resource: storage-hotel-01 (KB)
Price: 500 NOK/TB/year, discount: 400, threshold: 10 TB

| Day        | Quota (raw)      | Quota (TB) | Price  | Discount? | Formula          | Daily Cost             |
|------------|------------------|------------|--------|-----------|------------------|------------------------|
| 2026-01-01 | 10,000,000,000   | 10.0       | 400.00 | Yes       | 10 × 400 / 365  | 10.9589041095890410... |

Line total (full precision): 10.9589041095890410...
Line total (rounded): 10.96

Invoice total: 10.96
```

---

### SH-3: Discount transition mid-period

**Categories**: 1, 5

```text
Scenario: SH-3 — Quota grows past discount threshold mid-period
Period: 2026-01-01 to 2026-01-03
Resource: storage-hotel-01 (KB)
Price: 500 NOK/TB/year, discount: 400, threshold: 10 TB

| Day        | Quota (raw)      | Quota (TB) | Price  | Discount? | Formula          | Daily Cost             |
|------------|------------------|------------|--------|-----------|------------------|------------------------|
| 2026-01-01 | 9,000,000,000    | 9.0        | 500.00 | No        | 9 × 500 / 365   | 12.3287671232876712... |
| 2026-01-02 | 10,000,000,000   | 10.0       | 400.00 | Yes       | 10 × 400 / 365  | 10.9589041095890410... |
| 2026-01-03 | 10,000,000,000   | 10.0       | 400.00 | Yes       | 10 × 400 / 365  | 10.9589041095890410... |

Line total (full precision): 34.2465753424657532...
Line total (rounded): 34.25

Invoice total: 34.25
```

---

### SH-4: Three price periods in one invoice

**Categories**: 2

```text
Scenario: SH-4 — Price changes three times
Period: 2026-01-01 to 2026-01-06
Resource: storage-hotel-01 (KB), quota constant at 10 TB (discount applies for all)
Prices:
  P1: Jan 1–2: normal=500, discount=400, threshold=10 TB
  P2: Jan 3–4: normal=600, discount=480, threshold=10 TB
  P3: Jan 5–6: normal=700, discount=560, threshold=10 TB

| Day        | Quota (raw)      | Quota (TB) | Price  | Discount? | Formula          | Daily Cost             |
|------------|------------------|------------|--------|-----------|------------------|------------------------|
| 2026-01-01 | 10,000,000,000   | 10.0       | 400.00 | Yes       | 10 × 400 / 365  | 10.9589041095890410... |
| 2026-01-02 | 10,000,000,000   | 10.0       | 400.00 | Yes       | 10 × 400 / 365  | 10.9589041095890410... |
| 2026-01-03 | 10,000,000,000   | 10.0       | 480.00 | Yes       | 10 × 480 / 365  | 13.1506849315068493... |
| 2026-01-04 | 10,000,000,000   | 10.0       | 480.00 | Yes       | 10 × 480 / 365  | 13.1506849315068493... |
| 2026-01-05 | 10,000,000,000   | 10.0       | 560.00 | Yes       | 10 × 560 / 365  | 15.3424657534246575... |
| 2026-01-06 | 10,000,000,000   | 10.0       | 560.00 | Yes       | 10 × 560 / 365  | 15.3424657534246575... |

Line total (full precision): 78.9041095890410956...
Line total (rounded): 78.90

Invoice total: 78.90
```

---

### SH-5: Price change + discount threshold change

**Categories**: 2

```text
Scenario: SH-5 — Threshold drops, quota now qualifies for discount
Period: 2026-01-15 to 2026-01-16
Resource: storage-hotel-01 (KB), quota constant at 8 TB
Prices:
  P1: effective Jan 1–15: normal=500, discount=400, threshold=10 TB
  P2: effective Jan 16+:  normal=550, discount=450, threshold=5 TB

| Day        | Quota (raw)    | Quota (TB) | Price  | Discount? | Formula          | Daily Cost             |
|------------|----------------|------------|--------|-----------|------------------|------------------------|
| 2026-01-15 | 8,000,000,000  | 8.0        | 500.00 | No        | 8 × 500 / 365   | 10.9589041095890410... |
| 2026-01-16 | 8,000,000,000  | 8.0        | 450.00 | Yes       | 8 × 450 / 365   |  9.8630136986301369... |

Line total (full precision): 20.8219178082191779...
Line total (rounded): 20.82

Invoice total: 20.82
```

---

### SH-6: KB vs KIB on same invoice (two resources)

**Categories**: 3

```text
Scenario: SH-6 — Two resources, different quota units, different daily costs
Period: 2026-01-01 to 2026-01-01
Price: 500 NOK/TB/year, discount: 400, threshold: 10 TB

Resource A: storage-hotel-kb (KB), 10 TB → discount
| Day        | Quota (raw)      | Quota (TB) | Price  | Discount? | Formula           | Daily Cost             |
|------------|------------------|------------|--------|-----------|-------------------|------------------------|
| 2026-01-01 | 10,000,000,000   | 10.0       | 400.00 | Yes       | 10 × 400 / 365   | 10.9589041095890410... |

Line A total (full precision): 10.9589041095890410...
Line A total (rounded): 10.96

Resource B: storage-hotel-kib (KIB), 8.192 TB → no discount
  quota_raw = 8,000,000,000  →  quota_tb = 8,000,000,000 / 976,562,500 = 8.192
| Day        | Quota (raw)      | Quota (TB) | Price  | Discount? | Formula            | Daily Cost             |
|------------|------------------|------------|--------|-----------|--------------------|-----------------------|
| 2026-01-01 | 8,000,000,000    | 8.192      | 500.00 | No        | 8.192 × 500 / 365 | 11.2219178082191780... |

Line B total (full precision): 11.2219178082191780...
Line B total (rounded): 11.22

Invoice total: 10.96 + 11.22 = 22.18
```

---

### SH-7: Two resources, one discount one not

**Categories**: 3

```text
Scenario: SH-7 — Mixed discount eligibility
Period: 2026-01-01 to 2026-01-01
Price: 500 NOK/TB/year, discount: 400, threshold: 10 TB

Resource A: storage-hotel-big (KB), 10 TB → discount
| Day        | Quota (raw)      | Quota (TB) | Price  | Discount? | Formula          | Daily Cost             |
|------------|------------------|------------|--------|-----------|------------------|------------------------|
| 2026-01-01 | 10,000,000,000   | 10.0       | 400.00 | Yes       | 10 × 400 / 365  | 10.9589041095890410... |

Line A total (rounded): 10.96

Resource B: storage-hotel-small (KB), 5 TB → no discount
| Day        | Quota (raw)      | Quota (TB) | Price  | Discount? | Formula          | Daily Cost             |
|------------|------------------|------------|--------|-----------|------------------|------------------------|
| 2026-01-01 | 5,000,000,000    | 5.0        | 500.00 | No        | 5 × 500 / 365   |  6.8493150684931506... |

Line B total (rounded): 6.85

Invoice total: 10.96 + 6.85 = 17.81
```

---

### SH-8: Year-spanning invoice (leap → non-leap)

**Categories**: 4

```text
Scenario: SH-8 — Invoice crosses 2024 (leap) to 2025 (non-leap)
Period: 2024-12-30 to 2025-01-02
Resource: storage-hotel-01 (KB), constant 10 TB, discount applies
Price: 400 NOK/TB/year (discount), effective from 2024-01-01

| Day        | Quota (raw)      | Quota (TB) | Price  | Discount? | days_in_year | Formula          | Daily Cost             |
|------------|------------------|------------|--------|-----------|--------------|------------------|------------------------|
| 2024-12-30 | 10,000,000,000   | 10.0       | 400.00 | Yes       | 366          | 10 × 400 / 366  | 10.9289617486338797... |
| 2024-12-31 | 10,000,000,000   | 10.0       | 400.00 | Yes       | 366          | 10 × 400 / 366  | 10.9289617486338797... |
| 2025-01-01 | 10,000,000,000   | 10.0       | 400.00 | Yes       | 365          | 10 × 400 / 365  | 10.9589041095890410... |
| 2025-01-02 | 10,000,000,000   | 10.0       | 400.00 | Yes       | 365          | 10 × 400 / 365  | 10.9589041095890410... |

Line total (full precision): 43.7757317164458414...
Line total (rounded): 43.78

Invoice total: 43.78
```

---

### SH-9: Rounding — repeating decimal from KIB conversion

**Categories**: 5

```text
Scenario: SH-9 — KIB value producing non-integer TB
Period: 2026-01-01 to 2026-01-01
Resource: storage-hotel-kib (KIB)
Price: 500 NOK/TB/year, discount: 400, threshold: 10 TB

quota_raw = 7,000,000,000
quota_tb  = 7,000,000,000 / 976,562,500 = 7.168 (exact)

| Day        | Quota (raw)      | Quota (TB) | Price  | Discount? | Formula              | Daily Cost             |
|------------|------------------|------------|--------|-----------|----------------------|------------------------|
| 2026-01-01 | 7,000,000,000    | 7.168      | 500.00 | No        | 7.168 × 500 / 365   |  9.8191780821917808... |

Line total (full precision): 9.8191780821917808...
Line total (rounded): 9.82

Invoice total: 9.82
```

---

### SH-10: Rounding — 90-day accumulation test

**Categories**: 5

```text
Scenario: SH-10 — Many days to detect accumulated rounding drift
Period: 2026-01-01 to 2026-03-31 (90 days)
Resource: storage-hotel-01 (KB), constant 10 TB, discount applies
Price: 400 NOK/TB/year, threshold: 10 TB

Every day is identical:
  daily_cost = 10 × 400 / 365 = 10.9589041095890410...

Line total (full precision): 90 × 10.9589041095890410... = 986.3013698630136...
  → exact: 10 × 400 × 90 / 365 = 360000 / 365 = 986.3013698630136986...
Line total (rounded): 986.30

Invoice total: 986.30
```

---

### SH-11: Rounding — ROUND_HALF_UP boundary

**Categories**: 5

```text
Scenario: SH-11 — Daily cost lands exactly on .XX5 boundary
Period: 2026-01-01 to 2026-01-01
Resource: storage-hotel-01 (KB)
Price: 500 NOK/TB/year, discount: 400, threshold: 10 TB

quota_raw = 733,650,000
quota_tb  = 733,650,000 / 1,000,000,000 = 0.73365 (below threshold → no discount)

| Day        | Quota (raw)  | Quota (TB) | Price  | Discount? | Formula              | Daily Cost |
|------------|--------------|------------|--------|-----------|----------------------|------------|
| 2026-01-01 | 733,650,000  | 0.73365    | 500.00 | No        | 0.73365 × 500 / 365 | 1.00500    |

The daily cost is EXACTLY 1.005 (third decimal = 5).
ROUND_HALF_UP rounds 1.005 → 1.01 (rounds up).

Line total (full precision): 1.00500
Line total (rounded): 1.01

Invoice total: 1.01
```

---

### SH-12: Big integration test — 2026-01-01 to 2026-06-01

**Categories**: 2, 3, 7

```text
Scenario: SH-12 — Full integration with price changes, quota changes, discount transitions
Period: 2026-01-01 to 2026-06-01 (152 days, all in 2026 so days_in_year = 365)

Resources:
  Resource A: storage-hotel-alpha (KB)
  Resource B: storage-hotel-beta (KB)

Price periods (same price list, both resources use it):
  P1: Jan 1 – Feb 28:  normal=500, discount=400, threshold=10 TB
  P2: Mar 1 – Apr 30:  normal=550, discount=450, threshold=8 TB
  P3: May 1 – Jun 1:   normal=600, discount=480, threshold=8 TB

Resource A quota timeline:
  Jan 1 – Jan 31:   7,000,000,000 (7 TB)  → P1 threshold=10 → no discount
  Feb 1 – Feb 28:   9,000,000,000 (9 TB)  → P1 threshold=10 → no discount
  Mar 1 – Mar 31:   9,000,000,000 (9 TB)  → P2 threshold=8  → YES discount (9 >= 8)
  Apr 1 – Apr 30:  12,000,000,000 (12 TB) → P2 threshold=8  → YES discount (12 >= 8)
  May 1 – Jun 1:   12,000,000,000 (12 TB) → P3 threshold=8  → YES discount (12 >= 8)

Resource B quota timeline:
  Jan 1 – Feb 28:   5,000,000,000 (5 TB)  → P1 threshold=10 → no discount
  Mar 1 – Apr 30:   5,000,000,000 (5 TB)  → P2 threshold=8  → no discount (5 < 8)
  May 1 – Jun 1:   10,000,000,000 (10 TB) → P3 threshold=8  → YES discount (10 >= 8)

--- Resource A daily cost breakdown ---

Jan 1–31 (31 days): 7 TB × 500 / 365 = 3500 / 365 = 9.5890410958904109... per day
  Subtotal: 31 × 9.5890410958904109... = 297.2602739726027397...

Feb 1–28 (28 days): 9 TB × 500 / 365 = 4500 / 365 = 12.3287671232876712... per day
  Subtotal: 28 × 12.3287671232876712... = 345.2054794520547945...

Mar 1–31 (31 days): 9 TB × 450 / 365 = 4050 / 365 = 11.0958904109589041... per day
  Subtotal: 31 × 11.0958904109589041... = 343.9726027397260273...

Apr 1–30 (30 days): 12 TB × 450 / 365 = 5400 / 365 = 14.7945205479452054... per day
  Subtotal: 30 × 14.7945205479452054... = 443.8356164383561643...

May 1–Jun 1 (32 days): 12 TB × 480 / 365 = 5760 / 365 = 15.7808219178082191... per day
  Subtotal: 32 × 15.7808219178082191... = 504.9863013698630136...

Line A total (full precision):
  297.2602739726027397 + 345.2054794520547945 + 343.9726027397260273
  + 443.8356164383561643 + 504.9863013698630136
  = 1935.2602739726027394...

Line A total (rounded): 1935.26

--- Resource B daily cost breakdown ---

Jan 1–31 (31 days): 5 TB × 500 / 365 = 2500 / 365 = 6.8493150684931506... per day
  Subtotal: 31 × 6.8493150684931506... = 212.3287671232876712...

Feb 1–28 (28 days): 5 TB × 500 / 365 = 2500 / 365 = 6.8493150684931506... per day
  Subtotal: 28 × 6.8493150684931506... = 191.7808219178082191...

Mar 1–31 (31 days): 5 TB × 550 / 365 = 2750 / 365 = 7.5342465753424657... per day
  Subtotal: 31 × 7.5342465753424657... = 233.5616438356164383...

Apr 1–30 (30 days): 5 TB × 550 / 365 = 2750 / 365 = 7.5342465753424657... per day
  Subtotal: 30 × 7.5342465753424657... = 226.0273972602739726...

May 1–Jun 1 (32 days): 10 TB × 480 / 365 = 4800 / 365 = 13.1506849315068493... per day
  Subtotal: 32 × 13.1506849315068493... = 420.8219178082191780...

Line B total (full precision):
  212.3287671232876712 + 191.7808219178082191 + 233.5616438356164383
  + 226.0273972602739726 + 420.8219178082191780
  = 1284.5205479452054792...

Line B total (rounded): 1284.52

--- Invoice total ---

Invoice total: 1935.26 + 1284.52 = 3219.78
```

---

### SH-13: Two identical resources (aggregation)

**Categories**: 3

```text
Scenario: SH-13 — Two resources with identical quota and pricing
Period: 2026-01-01 to 2026-01-01
Price: 500 NOK/TB/year, discount: 400, threshold: 10 TB

Resource A: storage-hotel-alpha (KB), 10 TB → discount
| Day        | Quota (raw)      | Quota (TB) | Price  | Discount? | Formula          | Daily Cost             |
|------------|------------------|------------|--------|-----------|------------------|------------------------|
| 2026-01-01 | 10,000,000,000   | 10.0       | 400.00 | Yes       | 10 × 400 / 365  | 10.9589041095890410... |

Line A total (rounded): 10.96

Resource B: storage-hotel-beta (KB), 10 TB → discount (identical)
| Day        | Quota (raw)      | Quota (TB) | Price  | Discount? | Formula          | Daily Cost             |
|------------|------------------|------------|--------|-----------|------------------|------------------------|
| 2026-01-01 | 10,000,000,000   | 10.0       | 400.00 | Yes       | 10 × 400 / 365  | 10.9589041095890410... |

Line B total (rounded): 10.96

Invoice total: 10.96 + 10.96 = 21.92

Verification: invoice_total == 2 × line_total for identical resources.
```

---

### SH-14: Year-spanning invoice (non-leap → leap)

**Categories**: 4

```text
Scenario: SH-14 — Invoice crosses 2023 (non-leap) to 2024 (leap)
Period: 2023-12-30 to 2024-01-02
Resource: storage-hotel-01 (KB), constant 10 TB, discount applies
Price: 400 NOK/TB/year (discount), effective from 2023-01-01

| Day        | Quota (raw)      | Quota (TB) | Price  | Discount? | days_in_year | Formula          | Daily Cost             |
|------------|------------------|------------|--------|-----------|--------------|------------------|------------------------|
| 2023-12-30 | 10,000,000,000   | 10.0       | 400.00 | Yes       | 365          | 10 × 400 / 365  | 10.9589041095890410... |
| 2023-12-31 | 10,000,000,000   | 10.0       | 400.00 | Yes       | 365          | 10 × 400 / 365  | 10.9589041095890410... |
| 2024-01-01 | 10,000,000,000   | 10.0       | 400.00 | Yes       | 366          | 10 × 400 / 366  | 10.9289617486338797... |
| 2024-01-02 | 10,000,000,000   | 10.0       | 400.00 | Yes       | 366          | 10 × 400 / 366  | 10.9289617486338797... |

Note: Same total as SH-8 (43.78) but the divisor switch direction is reversed.
First 2 days use /365, last 2 use /366 (opposite of SH-8).

Line total (full precision): 43.7757317164458414...
Line total (rounded): 43.78

Invoice total: 43.78
```

---

### SH-15: Resource deleted mid-period

**Categories**: 6

```text
Scenario: SH-15 — deleted_at excludes deletion day and later from total
Period: 2026-01-01 to 2026-01-05 (5 days)
Resource: storage-hotel-01 (KB), 10 TB, discount applies
  deleted_at = 2026-01-04 (exclusive — Jan 4 is NOT billable)
Price: 400 NOK/TB/year (discount), threshold: 10 TB

Billable days: Jan 1, 2, 3 (3 out of 5)

| Day        | Quota (raw)      | Quota (TB) | Price  | Discount? | Formula          | Daily Cost             |
|------------|------------------|------------|--------|-----------|------------------|------------------------|
| 2026-01-01 | 10,000,000,000   | 10.0       | 400.00 | Yes       | 10 × 400 / 365  | 10.9589041095890410... |
| 2026-01-02 | 10,000,000,000   | 10.0       | 400.00 | Yes       | 10 × 400 / 365  | 10.9589041095890410... |
| 2026-01-03 | 10,000,000,000   | 10.0       | 400.00 | Yes       | 10 × 400 / 365  | 10.9589041095890410... |
| 2026-01-04 | — (not billable) | —          | —      | —         | —                | —                      |
| 2026-01-05 | — (not billable) | —          | —      | —         | —                | —                      |

Line total (full precision): 3 × 10.9589041095890410... = 32.8767123287671230...
Line total (rounded): 32.88

Invoice total: 32.88
```

---

### SH-16: Two resources, one deleted mid-period

**Categories**: 3, 6

```text
Scenario: SH-16 — Deletion affects one resource's line total but not the other
Period: 2026-01-01 to 2026-01-05 (5 days)
Price: 500 NOK/TB/year, discount: 400, threshold: 10 TB

Resource A: storage-hotel-active (KB), 10 TB, discount, NO deletion
  Billable days: 5

| Day        | Quota (raw)      | Quota (TB) | Price  | Discount? | Formula          | Daily Cost             |
|------------|------------------|------------|--------|-----------|------------------|------------------------|
| 2026-01-01 | 10,000,000,000   | 10.0       | 400.00 | Yes       | 10 × 400 / 365  | 10.9589041095890410... |
| 2026-01-02 | 10,000,000,000   | 10.0       | 400.00 | Yes       | 10 × 400 / 365  | 10.9589041095890410... |
| 2026-01-03 | 10,000,000,000   | 10.0       | 400.00 | Yes       | 10 × 400 / 365  | 10.9589041095890410... |
| 2026-01-04 | 10,000,000,000   | 10.0       | 400.00 | Yes       | 10 × 400 / 365  | 10.9589041095890410... |
| 2026-01-05 | 10,000,000,000   | 10.0       | 400.00 | Yes       | 10 × 400 / 365  | 10.9589041095890410... |

Line A total (full precision): 5 × 10.9589041095890410... = 54.7945205479452050...
Line A total (rounded): 54.79

Resource B: storage-hotel-deleted (KB), 10 TB, discount, deleted_at = 2026-01-03
  Billable days: 2 (Jan 1–2 only, Jan 3 is excluded)

| Day        | Quota (raw)      | Quota (TB) | Price  | Discount? | Formula          | Daily Cost             |
|------------|------------------|------------|--------|-----------|------------------|------------------------|
| 2026-01-01 | 10,000,000,000   | 10.0       | 400.00 | Yes       | 10 × 400 / 365  | 10.9589041095890410... |
| 2026-01-02 | 10,000,000,000   | 10.0       | 400.00 | Yes       | 10 × 400 / 365  | 10.9589041095890410... |

Line B total (full precision): 2 × 10.9589041095890410... = 21.9178082191780820...
Line B total (rounded): 21.92

Invoice total: 54.79 + 21.92 = 76.71
```

---

### SH-17: One-day effective price range

**Categories**: 2

```text
Scenario: SH-17 — Price valid for exactly one day
Period: 2026-01-01 to 2026-01-02
Resource: storage-hotel-01 (KB), constant 10 TB, discount applies
Prices:
  P1: effective Jan 1–Jan 1 only: normal=500, discount=400, threshold=10 TB
  P2: effective Jan 2+:           normal=600, discount=480, threshold=10 TB

| Day        | Quota (raw)      | Quota (TB) | Price  | Discount? | Formula          | Daily Cost             |
|------------|------------------|------------|--------|-----------|------------------|------------------------|
| 2026-01-01 | 10,000,000,000   | 10.0       | 400.00 | Yes       | 10 × 400 / 365  | 10.9589041095890410... |
| 2026-01-02 | 10,000,000,000   | 10.0       | 480.00 | Yes       | 10 × 480 / 365  | 13.1506849315068493... |

Line total (full precision): 24.1095890410958903...
Line total (rounded): 24.11

Invoice total: 24.11
```

---

## Pytest Code Examples

### Example: SH-3 — Discount transition mid-period

```python
class TestStorageHotelTotals:
    def test_sh3_discount_transition_mid_period(self, billing_account, price_list):
        """SH-3: Quota grows past discount threshold mid-period."""
        ResourcePrice.objects.create(
            price_list=price_list,
            resource_type=ResourcePrice.ResourceType.STORAGE_HOTEL_QUOTA,
            price_nok_per_tb_year=Decimal("500.00"),
            discount_price_nok_per_tb_year=Decimal("400.00"),
            discount_threshold_tb=Decimal("10.00"),
            effective_from=date(2026, 1, 1),
            effective_to=None,
        )
        sh = StorageHotel.objects.create(
            name="storage-hotel-01",
            filesystem_identifier="fs-001",
            quota_unit=StorageHotel.QuotaUnit.KB,
            billing_account=billing_account,
            status=StorageHotel.ResourceStatus.ACTIVE,
        )
        StorageHotelDailyQuota.objects.create(
            storage_hotel=sh, date=date(2026, 1, 1), quota_raw=9_000_000_000,
        )
        StorageHotelDailyQuota.objects.create(
            storage_hotel=sh, date=date(2026, 1, 2), quota_raw=10_000_000_000,
        )
        StorageHotelDailyQuota.objects.create(
            storage_hotel=sh, date=date(2026, 1, 3), quota_raw=10_000_000_000,
        )

        invoice = generate_invoice(
            billing_account_id=billing_account.pk,
            period_start=date(2026, 1, 1),
            period_end=date(2026, 1, 3),
        )

        # --- Verify daily costs (layer 1) ---
        daily_costs = InvoiceDailyCost.objects.filter(
            invoice=invoice
        ).order_by("date")
        assert daily_costs.count() == 3

        d1_expected = _db_round(Decimal("9") * Decimal("500") / Decimal("365"))
        d2_expected = _db_round(Decimal("10") * Decimal("400") / Decimal("365"))
        d3_expected = _db_round(Decimal("10") * Decimal("400") / Decimal("365"))

        assert daily_costs[0].daily_cost_nok == d1_expected
        assert daily_costs[0].discount_applied is False
        assert daily_costs[1].daily_cost_nok == d2_expected
        assert daily_costs[1].discount_applied is True
        assert daily_costs[2].daily_cost_nok == d3_expected
        assert daily_costs[2].discount_applied is True

        # --- Verify daily costs are NOT prematurely rounded to 2dp ---
        for dc in daily_costs:
            assert dc.daily_cost_nok != _money_round(dc.daily_cost_nok)

        # --- Verify line total (layer 2) ---
        line = InvoiceLine.objects.get(invoice=invoice)
        full_precision = (
            Decimal("9") * Decimal("500") / Decimal("365")
            + Decimal("10") * Decimal("400") / Decimal("365")
            + Decimal("10") * Decimal("400") / Decimal("365")
        )
        expected_line_total = _money_round(full_precision)
        assert line.total_cost_nok == expected_line_total

        # --- Verify invoice total (layer 3) ---
        assert invoice.total == expected_line_total  # single line, so same
```

### Example: SH-8 — Year-spanning invoice (leap → non-leap)

```python
    def test_sh8_year_spanning_leap_to_nonleap(self, billing_account, price_list):
        """SH-8: Invoice crosses 2024 (leap) to 2025 (non-leap)."""
        ResourcePrice.objects.create(
            price_list=price_list,
            resource_type=ResourcePrice.ResourceType.STORAGE_HOTEL_QUOTA,
            price_nok_per_tb_year=Decimal("500.00"),
            discount_price_nok_per_tb_year=Decimal("400.00"),
            discount_threshold_tb=Decimal("10.00"),
            effective_from=date(2024, 1, 1),
            effective_to=None,
        )
        sh = StorageHotel.objects.create(
            name="storage-hotel-01",
            filesystem_identifier="fs-001",
            quota_unit=StorageHotel.QuotaUnit.KB,
            billing_account=billing_account,
            status=StorageHotel.ResourceStatus.ACTIVE,
        )
        _create_quotas(sh, date(2024, 12, 30), date(2025, 1, 2), 10_000_000_000)

        invoice = generate_invoice(
            billing_account_id=billing_account.pk,
            period_start=date(2024, 12, 30),
            period_end=date(2025, 1, 2),
        )

        # --- Verify daily costs use correct divisor ---
        daily_costs = InvoiceDailyCost.objects.filter(
            invoice=invoice
        ).order_by("date")
        assert daily_costs.count() == 4

        # 2024 days use /366, 2025 days use /365
        d_leap = _db_round(Decimal("10") * Decimal("400") / Decimal("366"))
        d_nonleap = _db_round(Decimal("10") * Decimal("400") / Decimal("365"))

        assert daily_costs[0].daily_cost_nok == d_leap   # Dec 30
        assert daily_costs[1].daily_cost_nok == d_leap   # Dec 31
        assert daily_costs[2].daily_cost_nok == d_nonleap  # Jan 1
        assert daily_costs[3].daily_cost_nok == d_nonleap  # Jan 2

        # --- Verify line total ---
        line = InvoiceLine.objects.get(invoice=invoice)
        full_precision = (
            2 * (Decimal("10") * Decimal("400") / Decimal("366"))
            + 2 * (Decimal("10") * Decimal("400") / Decimal("365"))
        )
        expected_line_total = _money_round(full_precision)
        assert line.total_cost_nok == expected_line_total

        # --- Verify invoice total ---
        assert invoice.total == expected_line_total
```

### Example: SH-12 — Big integration test

```python
    def test_sh12_big_integration(self, billing_account, price_list):
        """SH-12: 152 days, 2 resources, 3 price periods, quota and discount transitions."""
        # --- Price periods ---
        ResourcePrice.objects.create(
            price_list=price_list,
            resource_type=ResourcePrice.ResourceType.STORAGE_HOTEL_QUOTA,
            price_nok_per_tb_year=Decimal("500.00"),
            discount_price_nok_per_tb_year=Decimal("400.00"),
            discount_threshold_tb=Decimal("10.00"),
            effective_from=date(2026, 1, 1),
            effective_to=date(2026, 2, 28),
        )
        ResourcePrice.objects.create(
            price_list=price_list,
            resource_type=ResourcePrice.ResourceType.STORAGE_HOTEL_QUOTA,
            price_nok_per_tb_year=Decimal("550.00"),
            discount_price_nok_per_tb_year=Decimal("450.00"),
            discount_threshold_tb=Decimal("8.00"),
            effective_from=date(2026, 3, 1),
            effective_to=date(2026, 4, 30),
        )
        ResourcePrice.objects.create(
            price_list=price_list,
            resource_type=ResourcePrice.ResourceType.STORAGE_HOTEL_QUOTA,
            price_nok_per_tb_year=Decimal("600.00"),
            discount_price_nok_per_tb_year=Decimal("480.00"),
            discount_threshold_tb=Decimal("8.00"),
            effective_from=date(2026, 5, 1),
            effective_to=None,
        )

        # --- Resource A: storage-hotel-alpha ---
        sh_a = StorageHotel.objects.create(
            name="storage-hotel-alpha",
            filesystem_identifier="fs-alpha",
            quota_unit=StorageHotel.QuotaUnit.KB,
            billing_account=billing_account,
            status=StorageHotel.ResourceStatus.ACTIVE,
        )
        _create_quotas_variable(sh_a, [
            (date(2026, 1, 1),  date(2026, 1, 31),  7_000_000_000),   # 7 TB
            (date(2026, 2, 1),  date(2026, 2, 28),  9_000_000_000),   # 9 TB
            (date(2026, 3, 1),  date(2026, 3, 31),  9_000_000_000),   # 9 TB
            (date(2026, 4, 1),  date(2026, 4, 30), 12_000_000_000),   # 12 TB
            (date(2026, 5, 1),  date(2026, 6, 1),  12_000_000_000),   # 12 TB
        ])

        # --- Resource B: storage-hotel-beta ---
        sh_b = StorageHotel.objects.create(
            name="storage-hotel-beta",
            filesystem_identifier="fs-beta",
            quota_unit=StorageHotel.QuotaUnit.KB,
            billing_account=billing_account,
            status=StorageHotel.ResourceStatus.ACTIVE,
        )
        _create_quotas_variable(sh_b, [
            (date(2026, 1, 1),  date(2026, 2, 28),  5_000_000_000),   # 5 TB
            (date(2026, 3, 1),  date(2026, 4, 30),  5_000_000_000),   # 5 TB
            (date(2026, 5, 1),  date(2026, 6, 1),  10_000_000_000),   # 10 TB
        ])

        invoice = generate_invoice(
            billing_account_id=billing_account.pk,
            period_start=date(2026, 1, 1),
            period_end=date(2026, 6, 1),
        )

        D = Decimal
        DIV = D("365")  # 2026 is not a leap year

        # --- Resource A expected ---
        # Jan: 7TB × 500 (no discount, 7 < 10) × 31 days
        # Feb: 9TB × 500 (no discount, 9 < 10) × 28 days
        # Mar: 9TB × 450 (discount, 9 >= 8) × 31 days
        # Apr: 12TB × 450 (discount, 12 >= 8) × 30 days
        # May-Jun1: 12TB × 480 (discount, 12 >= 8) × 32 days
        line_a_full = (
            31 * (D("7")  * D("500") / DIV)
            + 28 * (D("9")  * D("500") / DIV)
            + 31 * (D("9")  * D("450") / DIV)
            + 30 * (D("12") * D("450") / DIV)
            + 32 * (D("12") * D("480") / DIV)
        )
        line_a_rounded = _money_round(line_a_full)

        # --- Resource B expected ---
        # Jan: 5TB × 500 (no discount, 5 < 10) × 31 days
        # Feb: 5TB × 500 (no discount, 5 < 10) × 28 days
        # Mar: 5TB × 550 (no discount, 5 < 8) × 31 days
        # Apr: 5TB × 550 (no discount, 5 < 8) × 30 days
        # May-Jun1: 10TB × 480 (discount, 10 >= 8) × 32 days
        line_b_full = (
            31 * (D("5")  * D("500") / DIV)
            + 28 * (D("5")  * D("500") / DIV)
            + 31 * (D("5")  * D("550") / DIV)
            + 30 * (D("5")  * D("550") / DIV)
            + 32 * (D("10") * D("480") / DIV)
        )
        line_b_rounded = _money_round(line_b_full)

        expected_invoice_total = line_a_rounded + line_b_rounded

        # --- Verify daily cost count ---
        daily_count = InvoiceDailyCost.objects.filter(invoice=invoice).count()
        assert daily_count == 152 * 2  # 152 days × 2 resources

        # --- Spot-check daily costs at price period boundaries (layer 1) ---
        spot_checks = [
            # (resource_id, date, expected_daily_cost)
            (sh_a.pk, date(2026, 1, 1),  D("7")  * D("500") / DIV),  # Jan: no discount
            (sh_a.pk, date(2026, 3, 1),  D("9")  * D("450") / DIV),  # Mar: discount (threshold dropped)
            (sh_a.pk, date(2026, 5, 1),  D("12") * D("480") / DIV),  # May: new price, discount
            (sh_b.pk, date(2026, 1, 1),  D("5")  * D("500") / DIV),  # Jan: no discount
            (sh_b.pk, date(2026, 3, 1),  D("5")  * D("550") / DIV),  # Mar: no discount (5 < 8)
            (sh_b.pk, date(2026, 5, 1),  D("10") * D("480") / DIV),  # May: discount (10 >= 8)
        ]
        for res_id, day, expected in spot_checks:
            dc = InvoiceDailyCost.objects.get(
                invoice=invoice, resource_id=res_id, date=day,
            )
            assert dc.daily_cost_nok == _db_round(expected), (
                f"Mismatch on resource {res_id} day {day}"
            )
            # Verify daily cost is NOT prematurely rounded to 2dp
            assert dc.daily_cost_nok != _money_round(dc.daily_cost_nok)

        # --- Verify line totals (layer 2) ---
        lines = InvoiceLine.objects.filter(invoice=invoice).order_by("resource_id")
        assert lines.count() == 2

        line_a = lines.get(resource_id=sh_a.pk)
        line_b = lines.get(resource_id=sh_b.pk)

        assert line_a.total_cost_nok == line_a_rounded
        assert line_b.total_cost_nok == line_b_rounded

        # --- Verify invoice total (layer 3) ---
        assert invoice.total == expected_invoice_total

        # --- Verify invariant: sum of daily costs == line totals (before rounding) ---
        from django.db.models import Sum

        daily_sum_a = InvoiceDailyCost.objects.filter(
            invoice=invoice, resource_id=sh_a.pk,
        ).aggregate(total=Sum("daily_cost_nok"))["total"]

        daily_sum_b = InvoiceDailyCost.objects.filter(
            invoice=invoice, resource_id=sh_b.pk,
        ).aggregate(total=Sum("daily_cost_nok"))["total"]

        # Daily sums should match line totals within rounding tolerance
        assert abs(daily_sum_a - line_a_full) < D("0.01")
        assert abs(daily_sum_b - line_b_full) < D("0.01")
```
