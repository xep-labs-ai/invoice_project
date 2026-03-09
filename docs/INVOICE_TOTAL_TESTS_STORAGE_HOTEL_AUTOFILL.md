
Scenario: SH-18 — Missing middle days require autofill flag
Period: 2026-01-01 to 2026-01-31

Quota data exists for:
- 2026-01-01 to 2026-01-15: 10 TB
- 2026-01-20 to 2026-01-31: 10 TB

Missing:
- 2026-01-16 to 2026-01-19

Price:
- normal=500, discount=400, threshold=10 TB

Expected behavior:
- invoice creation without autofill-missing-days fails because quota coverage is incomplete
- invoice creation with autofill-missing-days succeeds
- missing days 2026-01-16 to 2026-01-19 are filled from the most recent prior known quota
- all 31 days are billed at 10 TB
- invoice total = 31 × (10 × 400 / 365) = 339.7260273972602739...
- rounded total = 339.73

---

Scenario: SH-20 — Missing end-of-period days are filled from the latest known quota
Period: 2026-01-01 to 2026-01-10

Quota data exists for:
- 2026-01-01 to 2026-01-07: 10 TB

Missing:
- 2026-01-08 to 2026-01-10

Expected behavior:
- without autofill: fail
- with autofill: succeed
- Jan 8–10 are filled as 10 TB
- total = 10 days at 10 TB discount price

---

Scenario: SH-21 — Autofill respects later explicit quota records
Period: 2026-01-01 to 2026-01-10

Quota data exists for:
- 2026-01-01 to 2026-01-03: 10 TB
- 2026-01-06 to 2026-01-10: 20 TB

Missing:
- 2026-01-04 to 2026-01-05

Expected behavior with autofill:
- Jan 4–5 are filled as 10 TB
- Jan 6–10 remain 20 TB
- autofill does not smear 10 TB over Jan 6–10

---

Scenario: SH-22 — Single missing day inherits previous known value only
Period: 2026-01-01 to 2026-01-03

Quota data exists for:
- 2026-01-01: 10 TB
- 2026-01-03: 20 TB

Missing:
- 2026-01-02

Expected behavior with autofill:
- Jan 2 is filled as 10 TB, not 20 TB
- total = (10 + 10 + 20) TB-days priced correctly

---

Scenario: SH-23 — Autofill applies per resource independently
Period: 2026-01-01 to 2026-01-05

Resource A:
- complete quota coverage for all 5 days at 10 TB

Resource B:
- quota for Jan 1–2 and Jan 5 only at 10 TB
- missing Jan 3–4

Expected behavior:
- without autofill: invoice fails because resource B is incomplete
- with autofill: invoice succeeds
- resource A is unchanged
- resource B gets Jan 3–4 filled
- both line totals are correct

---
Scenario: SH-25 — Multiple gaps pick the correct last known quota for each missing segment
Period: 2026-01-01 to 2026-01-12
Resource: storage-hotel-01 (KB)

Prices:
  P1: effective Jan 1+: normal=500, discount=400, threshold=10 TB

Quota records:
- Jan 1–2:  10 TB
- Jan 3–4:  missing
- Jan 5–6:  12 TB
- Jan 7–8:  missing
- Jan 9–12: 15 TB

Expected autofill:
- Jan 3–4 inherit 10 TB from Jan 2
- Jan 7–8 inherit 12 TB from Jan 6
- Jan 9–12 remain 15 TB from explicit records

| Day        | Quota (TB) | Source     | Price  | Discount? | Formula           | Daily Cost             |
|------------|------------|------------|--------|-----------|-------------------|------------------------|
| 2026-01-01 | 10         | explicit   | 400.00 | yes       | 10 × 400 / 365   | 10.9589041095890410... |
| 2026-01-02 | 10         | explicit   | 400.00 | yes       | 10 × 400 / 365   | 10.9589041095890410... |
| 2026-01-03 | 10         | autofill   | 400.00 | yes       | 10 × 400 / 365   | 10.9589041095890410... |
| 2026-01-04 | 10         | autofill   | 400.00 | yes       | 10 × 400 / 365   | 10.9589041095890410... |
| 2026-01-05 | 12         | explicit   | 400.00 | yes       | 12 × 400 / 365   | 13.1506849315068493... |
| 2026-01-06 | 12         | explicit   | 400.00 | yes       | 12 × 400 / 365   | 13.1506849315068493... |
| 2026-01-07 | 12         | autofill   | 400.00 | yes       | 12 × 400 / 365   | 13.1506849315068493... |
| 2026-01-08 | 12         | autofill   | 400.00 | yes       | 12 × 400 / 365   | 13.1506849315068493... |
| 2026-01-09 | 15         | explicit   | 400.00 | yes       | 15 × 400 / 365   | 16.4383561643835616... |
| 2026-01-10 | 15         | explicit   | 400.00 | yes       | 15 × 400 / 365   | 16.4383561643835616... |
| 2026-01-11 | 15         | explicit   | 400.00 | yes       | 15 × 400 / 365   | 16.4383561643835616... |
| 2026-01-12 | 15         | explicit   | 400.00 | yes       | 15 × 400 / 365   | 16.4383561643835616... |

Line total (full precision):
  (4 × 10 × 400 / 365)
+ (4 × 12 × 400 / 365)
+ (4 × 15 × 400 / 365)
= 162.1917808219178082...

Line total (rounded): 162.19
Invoice total: 162.19
