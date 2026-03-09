"""
Invoice total tests for StorageHotel.

Covers all scenarios from docs/INVOICE_TOTAL_TESTS_STORAGE_HOTEL.md (SH-1 to SH-17)
and failure categories from docs/INVOICE_TOTAL_TEST_TEMPLATE.md (F1 to F4).

Each test verifies the three-layer rounding chain:
  1. Daily costs stored at full precision (10dp)
  2. Line totals rounded to 2dp (ROUND_HALF_UP)
  3. Invoice total = exact sum of rounded line totals
"""

import pytest
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP

from django.db.models import Sum

from apps.billing.models import (
    BillingAccount,
    Invoice,
    InvoiceDailyCost,
    InvoiceLine,
    PriceList,
    ResourcePrice,
    StorageHotel,
    StorageHotelDailyQuota,
)
from apps.billing.services.generate_invoice import (
    InvoiceGenerationError,
    MissingPriceError,
    MissingQuotaDaysError,
    generate_invoice,
)

# ---------------------------------------------------------------------------
# Precision helpers
# ---------------------------------------------------------------------------

DB_PRECISION = Decimal("0.0000000001")  # 10 decimal places
TWO_PLACES = Decimal("0.01")


def _db_round(value: Decimal) -> Decimal:
    """Round to DB field precision (10 decimal places)."""
    return value.quantize(DB_PRECISION, rounding=ROUND_HALF_UP)


def _money_round(value: Decimal) -> Decimal:
    """Round to 2 decimal places (line/invoice total precision)."""
    return value.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


# ---------------------------------------------------------------------------
# Quota creation helpers
# ---------------------------------------------------------------------------


def _create_quotas(storage_hotel, start, end, quota_raw):
    """Create daily quota rows for a date range with constant value."""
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


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def price_list(db):
    return PriceList.objects.create(name="Standard")


@pytest.fixture
def billing_account(db, price_list):
    return BillingAccount.objects.create(
        name="Test Account",
        org_identifier="TEST-TOTALS-001",
        price_list=price_list,
    )


# ---------------------------------------------------------------------------
# Category 1: Single Resource, Single Price Period (SH-1, SH-2, SH-3)
# Category 2: Single Resource, Multiple Price Periods (SH-4, SH-5, SH-17)
# Category 3: Multi-Resource, Same Account (SH-6, SH-7, SH-13)
# Category 4: Leap Year and Year-Spanning (SH-8, SH-14)
# Category 5: Rounding Edge Cases (SH-9, SH-10, SH-11)
# Category 6: Deleted / Lifecycle (SH-15, SH-16)
# Category 7: Integration / Big Scenario (SH-12)
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestStorageHotelTotals:
    """Success-path invoice total tests (SH-1 through SH-17)."""

    # -----------------------------------------------------------------------
    # SH-1: Single day, below discount threshold
    # -----------------------------------------------------------------------
    def test_sh1_single_day_no_discount(self, billing_account, price_list):
        """
        SH-1: Single day, 9 TB (KB), below 10 TB threshold → normal price.
        daily_cost = 9 × 500 / 365 = 12.3287671232876712...
        Line total (rounded): 12.33
        Invoice total: 12.33
        """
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
            filesystem_identifier="fs-sh1",
            quota_unit=StorageHotel.QuotaUnit.KB,
            billing_account=billing_account,
            status=StorageHotel.ResourceStatus.ACTIVE,
        )
        StorageHotelDailyQuota.objects.create(
            storage_hotel=sh, date=date(2026, 1, 1), quota_raw=9_000_000_000,
        )

        invoice = generate_invoice(
            billing_account_id=billing_account.pk,
            period_start=date(2026, 1, 1),
            period_end=date(2026, 1, 1),
        )

        # Layer 1: daily cost at full precision
        dc = InvoiceDailyCost.objects.get(invoice=invoice)
        expected_daily = _db_round(Decimal("9") * Decimal("500") / Decimal("365"))
        assert dc.daily_cost_nok == expected_daily
        assert dc.discount_applied is False
        # Prove NOT prematurely rounded to 2dp
        assert dc.daily_cost_nok != _money_round(dc.daily_cost_nok)

        # Layer 2: line total rounded to 2dp
        line = InvoiceLine.objects.get(invoice=invoice)
        full_precision = Decimal("9") * Decimal("500") / Decimal("365")
        assert line.total_cost_nok == _money_round(full_precision)
        assert line.total_cost_nok == Decimal("12.33")

        # Layer 3: invoice total
        assert invoice.total == Decimal("12.33")

    # -----------------------------------------------------------------------
    # SH-2: Single day, at exact discount threshold
    # -----------------------------------------------------------------------
    def test_sh2_single_day_at_exact_threshold(self, billing_account, price_list):
        """
        SH-2: 10 TB exactly at threshold → discount price.
        daily_cost = 10 × 400 / 365 = 10.9589041095890410...
        Line total (rounded): 10.96
        Invoice total: 10.96
        """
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
            filesystem_identifier="fs-sh2",
            quota_unit=StorageHotel.QuotaUnit.KB,
            billing_account=billing_account,
            status=StorageHotel.ResourceStatus.ACTIVE,
        )
        StorageHotelDailyQuota.objects.create(
            storage_hotel=sh, date=date(2026, 1, 1), quota_raw=10_000_000_000,
        )

        invoice = generate_invoice(
            billing_account_id=billing_account.pk,
            period_start=date(2026, 1, 1),
            period_end=date(2026, 1, 1),
        )

        dc = InvoiceDailyCost.objects.get(invoice=invoice)
        expected_daily = _db_round(Decimal("10") * Decimal("400") / Decimal("365"))
        assert dc.daily_cost_nok == expected_daily
        assert dc.discount_applied is True
        assert dc.daily_cost_nok != _money_round(dc.daily_cost_nok)

        line = InvoiceLine.objects.get(invoice=invoice)
        full_precision = Decimal("10") * Decimal("400") / Decimal("365")
        assert line.total_cost_nok == _money_round(full_precision)
        assert line.total_cost_nok == Decimal("10.96")

        assert invoice.total == Decimal("10.96")

    # -----------------------------------------------------------------------
    # SH-3: Discount transition mid-period
    # -----------------------------------------------------------------------
    def test_sh3_discount_transition_mid_period(self, billing_account, price_list):
        """
        SH-3: Quota grows past discount threshold mid-period.
        Day 1: 9 TB × 500/365, Day 2-3: 10 TB × 400/365
        Line total (full precision): 34.2465753424657532...
        Line total (rounded): 34.25
        """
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
            filesystem_identifier="fs-sh3",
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

        # Layer 1: daily costs
        daily_costs = InvoiceDailyCost.objects.filter(
            invoice=invoice,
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

        # Prove daily costs are NOT prematurely rounded to 2dp
        for dc in daily_costs:
            assert dc.daily_cost_nok != _money_round(dc.daily_cost_nok)

        # Layer 2: line total
        line = InvoiceLine.objects.get(invoice=invoice)
        full_precision = (
            Decimal("9") * Decimal("500") / Decimal("365")
            + Decimal("10") * Decimal("400") / Decimal("365")
            + Decimal("10") * Decimal("400") / Decimal("365")
        )
        expected_line_total = _money_round(full_precision)
        assert line.total_cost_nok == expected_line_total
        assert line.total_cost_nok == Decimal("34.25")

        # Layer 3: invoice total
        assert invoice.total == expected_line_total

    # -----------------------------------------------------------------------
    # SH-4: Three price periods in one invoice
    # -----------------------------------------------------------------------
    def test_sh4_three_price_periods(self, billing_account, price_list):
        """
        SH-4: Price changes three times over 6 days.
        P1 (Jan 1-2): discount=400, P2 (Jan 3-4): discount=480, P3 (Jan 5-6): discount=560
        All at 10 TB → discount applies.
        Line total (rounded): 78.90
        """
        ResourcePrice.objects.create(
            price_list=price_list,
            resource_type=ResourcePrice.ResourceType.STORAGE_HOTEL_QUOTA,
            price_nok_per_tb_year=Decimal("500.00"),
            discount_price_nok_per_tb_year=Decimal("400.00"),
            discount_threshold_tb=Decimal("10.00"),
            effective_from=date(2026, 1, 1),
            effective_to=date(2026, 1, 2),
        )
        ResourcePrice.objects.create(
            price_list=price_list,
            resource_type=ResourcePrice.ResourceType.STORAGE_HOTEL_QUOTA,
            price_nok_per_tb_year=Decimal("600.00"),
            discount_price_nok_per_tb_year=Decimal("480.00"),
            discount_threshold_tb=Decimal("10.00"),
            effective_from=date(2026, 1, 3),
            effective_to=date(2026, 1, 4),
        )
        ResourcePrice.objects.create(
            price_list=price_list,
            resource_type=ResourcePrice.ResourceType.STORAGE_HOTEL_QUOTA,
            price_nok_per_tb_year=Decimal("700.00"),
            discount_price_nok_per_tb_year=Decimal("560.00"),
            discount_threshold_tb=Decimal("10.00"),
            effective_from=date(2026, 1, 5),
            effective_to=date(2026, 1, 6),
        )
        sh = StorageHotel.objects.create(
            name="storage-hotel-01",
            filesystem_identifier="fs-sh4",
            quota_unit=StorageHotel.QuotaUnit.KB,
            billing_account=billing_account,
            status=StorageHotel.ResourceStatus.ACTIVE,
        )
        _create_quotas(sh, date(2026, 1, 1), date(2026, 1, 6), 10_000_000_000)

        invoice = generate_invoice(
            billing_account_id=billing_account.pk,
            period_start=date(2026, 1, 1),
            period_end=date(2026, 1, 6),
        )

        # Layer 1: verify daily costs use correct price for each period
        daily_costs = InvoiceDailyCost.objects.filter(
            invoice=invoice,
        ).order_by("date")
        assert daily_costs.count() == 6

        D = Decimal
        DIV = D("365")

        expected_prices = [
            D("400"), D("400"),  # P1
            D("480"), D("480"),  # P2
            D("560"), D("560"),  # P3
        ]
        for dc, price in zip(daily_costs, expected_prices):
            assert dc.daily_cost_nok == _db_round(D("10") * price / DIV)
            assert dc.discount_applied is True
            assert dc.daily_cost_nok != _money_round(dc.daily_cost_nok)

        # Layer 2: line total
        line = InvoiceLine.objects.get(invoice=invoice)
        full_precision = (
            2 * (D("10") * D("400") / DIV)
            + 2 * (D("10") * D("480") / DIV)
            + 2 * (D("10") * D("560") / DIV)
        )
        assert line.total_cost_nok == _money_round(full_precision)
        assert line.total_cost_nok == D("78.90")

        # Layer 3: invoice total
        assert invoice.total == D("78.90")

    # -----------------------------------------------------------------------
    # SH-5: Price change + discount threshold change
    # -----------------------------------------------------------------------
    def test_sh5_price_change_plus_threshold_change(self, billing_account, price_list):
        """
        SH-5: Threshold drops from 10 to 5, quota is 8 TB.
        Day 1 (Jan 15): P1, 8 < 10 → no discount, 8×500/365
        Day 2 (Jan 16): P2, 8 >= 5 → discount, 8×450/365
        Line total (rounded): 20.82
        """
        ResourcePrice.objects.create(
            price_list=price_list,
            resource_type=ResourcePrice.ResourceType.STORAGE_HOTEL_QUOTA,
            price_nok_per_tb_year=Decimal("500.00"),
            discount_price_nok_per_tb_year=Decimal("400.00"),
            discount_threshold_tb=Decimal("10.00"),
            effective_from=date(2026, 1, 1),
            effective_to=date(2026, 1, 15),
        )
        ResourcePrice.objects.create(
            price_list=price_list,
            resource_type=ResourcePrice.ResourceType.STORAGE_HOTEL_QUOTA,
            price_nok_per_tb_year=Decimal("550.00"),
            discount_price_nok_per_tb_year=Decimal("450.00"),
            discount_threshold_tb=Decimal("5.00"),
            effective_from=date(2026, 1, 16),
            effective_to=None,
        )
        sh = StorageHotel.objects.create(
            name="storage-hotel-01",
            filesystem_identifier="fs-sh5",
            quota_unit=StorageHotel.QuotaUnit.KB,
            billing_account=billing_account,
            status=StorageHotel.ResourceStatus.ACTIVE,
        )
        _create_quotas(sh, date(2026, 1, 15), date(2026, 1, 16), 8_000_000_000)

        invoice = generate_invoice(
            billing_account_id=billing_account.pk,
            period_start=date(2026, 1, 15),
            period_end=date(2026, 1, 16),
        )

        D = Decimal
        DIV = D("365")

        daily_costs = InvoiceDailyCost.objects.filter(
            invoice=invoice,
        ).order_by("date")
        assert daily_costs.count() == 2

        # Jan 15: no discount (8 < 10)
        assert daily_costs[0].daily_cost_nok == _db_round(D("8") * D("500") / DIV)
        assert daily_costs[0].discount_applied is False
        # Jan 16: discount (8 >= 5)
        assert daily_costs[1].daily_cost_nok == _db_round(D("8") * D("450") / DIV)
        assert daily_costs[1].discount_applied is True

        for dc in daily_costs:
            assert dc.daily_cost_nok != _money_round(dc.daily_cost_nok)

        line = InvoiceLine.objects.get(invoice=invoice)
        full_precision = (
            D("8") * D("500") / DIV
            + D("8") * D("450") / DIV
        )
        assert line.total_cost_nok == _money_round(full_precision)
        assert line.total_cost_nok == D("20.82")

        assert invoice.total == D("20.82")

    # -----------------------------------------------------------------------
    # SH-6: KB vs KIB on same invoice (two resources)
    # -----------------------------------------------------------------------
    def test_sh6_kb_vs_kib_two_resources(self, billing_account, price_list):
        """
        SH-6: Resource A (KB, 10 TB → discount), Resource B (KIB, 8.192 TB → no discount).
        Line A (rounded): 10.96
        Line B (rounded): 11.22
        Invoice total: 22.18
        """
        ResourcePrice.objects.create(
            price_list=price_list,
            resource_type=ResourcePrice.ResourceType.STORAGE_HOTEL_QUOTA,
            price_nok_per_tb_year=Decimal("500.00"),
            discount_price_nok_per_tb_year=Decimal("400.00"),
            discount_threshold_tb=Decimal("10.00"),
            effective_from=date(2026, 1, 1),
            effective_to=None,
        )
        sh_kb = StorageHotel.objects.create(
            name="storage-hotel-kb",
            filesystem_identifier="fs-sh6-kb",
            quota_unit=StorageHotel.QuotaUnit.KB,
            billing_account=billing_account,
            status=StorageHotel.ResourceStatus.ACTIVE,
        )
        sh_kib = StorageHotel.objects.create(
            name="storage-hotel-kib",
            filesystem_identifier="fs-sh6-kib",
            quota_unit=StorageHotel.QuotaUnit.KIB,
            billing_account=billing_account,
            status=StorageHotel.ResourceStatus.ACTIVE,
        )
        # Resource A: 10 TB in KB = 10,000,000,000
        StorageHotelDailyQuota.objects.create(
            storage_hotel=sh_kb, date=date(2026, 1, 1), quota_raw=10_000_000_000,
        )
        # Resource B: 8,000,000,000 KIB → 8,000,000,000 / 976,562,500 = 8.192 TB
        StorageHotelDailyQuota.objects.create(
            storage_hotel=sh_kib, date=date(2026, 1, 1), quota_raw=8_000_000_000,
        )

        invoice = generate_invoice(
            billing_account_id=billing_account.pk,
            period_start=date(2026, 1, 1),
            period_end=date(2026, 1, 1),
        )

        D = Decimal
        DIV = D("365")
        KIB_PER_TB = D("976562500")

        # Layer 1: daily costs
        dc_kb = InvoiceDailyCost.objects.get(invoice=invoice, resource_id=sh_kb.pk)
        dc_kib = InvoiceDailyCost.objects.get(invoice=invoice, resource_id=sh_kib.pk)

        assert dc_kb.quota_tb == D("10")
        assert dc_kb.discount_applied is True
        assert dc_kb.daily_cost_nok == _db_round(D("10") * D("400") / DIV)

        quota_tb_kib = D("8000000000") / KIB_PER_TB  # 8.192
        assert dc_kib.quota_tb == _db_round(quota_tb_kib)
        assert dc_kib.discount_applied is False  # 8.192 < 10
        assert dc_kib.daily_cost_nok == _db_round(quota_tb_kib * D("500") / DIV)

        # Layer 2: line totals
        line_kb = InvoiceLine.objects.get(invoice=invoice, resource_id=sh_kb.pk)
        line_kib = InvoiceLine.objects.get(invoice=invoice, resource_id=sh_kib.pk)

        line_a_full = D("10") * D("400") / DIV
        line_b_full = quota_tb_kib * D("500") / DIV

        assert line_kb.total_cost_nok == _money_round(line_a_full)
        assert line_kb.total_cost_nok == D("10.96")
        assert line_kib.total_cost_nok == _money_round(line_b_full)
        assert line_kib.total_cost_nok == D("11.22")

        # Layer 3: invoice total = sum of rounded line totals
        assert invoice.total == D("10.96") + D("11.22")
        assert invoice.total == D("22.18")

    # -----------------------------------------------------------------------
    # SH-7: Two resources, one discount one not
    # -----------------------------------------------------------------------
    def test_sh7_two_resources_mixed_discount(self, billing_account, price_list):
        """
        SH-7: Resource A (10 TB → discount), Resource B (5 TB → no discount).
        Line A (rounded): 10.96
        Line B (rounded): 6.85
        Invoice total: 17.81
        """
        ResourcePrice.objects.create(
            price_list=price_list,
            resource_type=ResourcePrice.ResourceType.STORAGE_HOTEL_QUOTA,
            price_nok_per_tb_year=Decimal("500.00"),
            discount_price_nok_per_tb_year=Decimal("400.00"),
            discount_threshold_tb=Decimal("10.00"),
            effective_from=date(2026, 1, 1),
            effective_to=None,
        )
        sh_big = StorageHotel.objects.create(
            name="storage-hotel-big",
            filesystem_identifier="fs-sh7-big",
            quota_unit=StorageHotel.QuotaUnit.KB,
            billing_account=billing_account,
            status=StorageHotel.ResourceStatus.ACTIVE,
        )
        sh_small = StorageHotel.objects.create(
            name="storage-hotel-small",
            filesystem_identifier="fs-sh7-small",
            quota_unit=StorageHotel.QuotaUnit.KB,
            billing_account=billing_account,
            status=StorageHotel.ResourceStatus.ACTIVE,
        )
        StorageHotelDailyQuota.objects.create(
            storage_hotel=sh_big, date=date(2026, 1, 1), quota_raw=10_000_000_000,
        )
        StorageHotelDailyQuota.objects.create(
            storage_hotel=sh_small, date=date(2026, 1, 1), quota_raw=5_000_000_000,
        )

        invoice = generate_invoice(
            billing_account_id=billing_account.pk,
            period_start=date(2026, 1, 1),
            period_end=date(2026, 1, 1),
        )

        D = Decimal
        DIV = D("365")

        dc_big = InvoiceDailyCost.objects.get(invoice=invoice, resource_id=sh_big.pk)
        dc_small = InvoiceDailyCost.objects.get(invoice=invoice, resource_id=sh_small.pk)
        assert dc_big.discount_applied is True
        assert dc_small.discount_applied is False

        line_big = InvoiceLine.objects.get(invoice=invoice, resource_id=sh_big.pk)
        line_small = InvoiceLine.objects.get(invoice=invoice, resource_id=sh_small.pk)

        assert line_big.total_cost_nok == _money_round(D("10") * D("400") / DIV)
        assert line_big.total_cost_nok == D("10.96")
        assert line_small.total_cost_nok == _money_round(D("5") * D("500") / DIV)
        assert line_small.total_cost_nok == D("6.85")

        assert invoice.total == D("10.96") + D("6.85")
        assert invoice.total == D("17.81")

    # -----------------------------------------------------------------------
    # SH-8: Year-spanning invoice (leap → non-leap)
    # -----------------------------------------------------------------------
    def test_sh8_year_spanning_leap_to_nonleap(self, billing_account, price_list):
        """
        SH-8: Invoice crosses 2024 (leap) to 2025 (non-leap).
        Dec 30-31 use /366, Jan 1-2 use /365.
        Line total (rounded): 43.78
        """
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
            filesystem_identifier="fs-sh8",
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

        D = Decimal

        # Layer 1: verify correct divisor per day
        daily_costs = InvoiceDailyCost.objects.filter(
            invoice=invoice,
        ).order_by("date")
        assert daily_costs.count() == 4

        d_leap = _db_round(D("10") * D("400") / D("366"))
        d_nonleap = _db_round(D("10") * D("400") / D("365"))

        assert daily_costs[0].daily_cost_nok == d_leap     # Dec 30
        assert daily_costs[1].daily_cost_nok == d_leap     # Dec 31
        assert daily_costs[2].daily_cost_nok == d_nonleap  # Jan 1
        assert daily_costs[3].daily_cost_nok == d_nonleap  # Jan 2

        # Layer 2: line total
        line = InvoiceLine.objects.get(invoice=invoice)
        full_precision = (
            2 * (D("10") * D("400") / D("366"))
            + 2 * (D("10") * D("400") / D("365"))
        )
        expected_line_total = _money_round(full_precision)
        assert line.total_cost_nok == expected_line_total
        assert line.total_cost_nok == D("43.78")

        # Layer 3: invoice total
        assert invoice.total == D("43.78")

    # -----------------------------------------------------------------------
    # SH-9: KIB value producing non-integer TB (repeating decimal)
    # -----------------------------------------------------------------------
    def test_sh9_kib_repeating_decimal(self, billing_account, price_list):
        """
        SH-9: 7,000,000,000 KIB → 7.168 TB → no discount.
        daily_cost = 7.168 × 500 / 365 = 9.8191780821917808...
        Line total (rounded): 9.82
        """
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
            name="storage-hotel-kib",
            filesystem_identifier="fs-sh9",
            quota_unit=StorageHotel.QuotaUnit.KIB,
            billing_account=billing_account,
            status=StorageHotel.ResourceStatus.ACTIVE,
        )
        StorageHotelDailyQuota.objects.create(
            storage_hotel=sh, date=date(2026, 1, 1), quota_raw=7_000_000_000,
        )

        invoice = generate_invoice(
            billing_account_id=billing_account.pk,
            period_start=date(2026, 1, 1),
            period_end=date(2026, 1, 1),
        )

        D = Decimal
        KIB_PER_TB = D("976562500")
        quota_tb = D("7000000000") / KIB_PER_TB  # 7.168

        dc = InvoiceDailyCost.objects.get(invoice=invoice)
        assert dc.quota_tb == _db_round(quota_tb)
        assert dc.discount_applied is False  # 7.168 < 10
        assert dc.daily_cost_nok == _db_round(quota_tb * D("500") / D("365"))
        assert dc.daily_cost_nok != _money_round(dc.daily_cost_nok)

        line = InvoiceLine.objects.get(invoice=invoice)
        full_precision = quota_tb * D("500") / D("365")
        assert line.total_cost_nok == _money_round(full_precision)
        assert line.total_cost_nok == D("9.82")

        assert invoice.total == D("9.82")

    # -----------------------------------------------------------------------
    # SH-10: 90-day accumulation test
    # -----------------------------------------------------------------------
    def test_sh10_90_day_accumulation(self, billing_account, price_list):
        """
        SH-10: 90 days of constant 10 TB at discount.
        daily_cost = 10 × 400 / 365 = 10.9589041095890410... each day
        Line total = 90 × 10.9589... = 986.3013698630136...
        Line total (rounded): 986.30
        """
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
            filesystem_identifier="fs-sh10",
            quota_unit=StorageHotel.QuotaUnit.KB,
            billing_account=billing_account,
            status=StorageHotel.ResourceStatus.ACTIVE,
        )
        _create_quotas(sh, date(2026, 1, 1), date(2026, 3, 31), 10_000_000_000)

        invoice = generate_invoice(
            billing_account_id=billing_account.pk,
            period_start=date(2026, 1, 1),
            period_end=date(2026, 3, 31),
        )

        D = Decimal
        DIV = D("365")

        daily_costs = InvoiceDailyCost.objects.filter(invoice=invoice)
        assert daily_costs.count() == 90

        # Spot check first and last day
        first_dc = daily_costs.order_by("date").first()
        last_dc = daily_costs.order_by("date").last()
        expected_daily = _db_round(D("10") * D("400") / DIV)
        assert first_dc.daily_cost_nok == expected_daily
        assert last_dc.daily_cost_nok == expected_daily

        # Layer 2: line total
        line = InvoiceLine.objects.get(invoice=invoice)
        full_precision = 90 * (D("10") * D("400") / DIV)
        assert line.total_cost_nok == _money_round(full_precision)
        assert line.total_cost_nok == D("986.30")

        # Verify sum of stored daily costs ≈ full precision (within tolerance)
        daily_sum = daily_costs.aggregate(total=Sum("daily_cost_nok"))["total"]
        assert abs(daily_sum - full_precision) < D("0.01")

        # Layer 3: invoice total
        assert invoice.total == D("986.30")

    # -----------------------------------------------------------------------
    # SH-11: ROUND_HALF_UP boundary
    # -----------------------------------------------------------------------
    def test_sh11_round_half_up_boundary(self, billing_account, price_list):
        """
        SH-11: Daily cost lands exactly on .XX5 boundary.
        quota_raw = 733,650,000 → 0.73365 TB → no discount
        daily_cost = 0.73365 × 500 / 365 = 1.005 exactly
        ROUND_HALF_UP(1.005) = 1.01 (rounds UP)
        Line total (rounded): 1.01
        """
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
            filesystem_identifier="fs-sh11",
            quota_unit=StorageHotel.QuotaUnit.KB,
            billing_account=billing_account,
            status=StorageHotel.ResourceStatus.ACTIVE,
        )
        StorageHotelDailyQuota.objects.create(
            storage_hotel=sh, date=date(2026, 1, 1), quota_raw=733_650_000,
        )

        invoice = generate_invoice(
            billing_account_id=billing_account.pk,
            period_start=date(2026, 1, 1),
            period_end=date(2026, 1, 1),
        )

        D = Decimal
        quota_tb = D("733650000") / D("1000000000")  # 0.73365
        daily_cost = quota_tb * D("500") / D("365")

        # Verify the daily cost is exactly 1.005
        assert daily_cost == D("1.005")

        dc = InvoiceDailyCost.objects.get(invoice=invoice)
        assert dc.discount_applied is False

        # Line total should round UP to 1.01 (not 1.00)
        line = InvoiceLine.objects.get(invoice=invoice)
        assert line.total_cost_nok == D("1.01")

        assert invoice.total == D("1.01")

    # -----------------------------------------------------------------------
    # SH-12: Big integration test — 152 days, 2 resources, 3 price periods
    # -----------------------------------------------------------------------
    def test_sh12_big_integration(self, billing_account, price_list):
        """
        SH-12: 152 days (2026-01-01 to 2026-06-01), 2 resources, 3 price periods,
        quota and discount transitions.
        Line A (rounded): 1935.26
        Line B (rounded): 1284.52
        Invoice total: 3219.78
        """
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
        line_a_full = (
            31 * (D("7")  * D("500") / DIV)   # Jan: no discount (7 < 10)
            + 28 * (D("9")  * D("500") / DIV) # Feb: no discount (9 < 10)
            + 31 * (D("9")  * D("450") / DIV) # Mar: discount (9 >= 8)
            + 30 * (D("12") * D("450") / DIV) # Apr: discount (12 >= 8)
            + 32 * (D("12") * D("480") / DIV) # May-Jun1: discount (12 >= 8)
        )
        line_a_rounded = _money_round(line_a_full)

        # --- Resource B expected ---
        line_b_full = (
            31 * (D("5")  * D("500") / DIV)   # Jan: no discount (5 < 10)
            + 28 * (D("5")  * D("500") / DIV) # Feb: no discount (5 < 10)
            + 31 * (D("5")  * D("550") / DIV) # Mar: no discount (5 < 8)
            + 30 * (D("5")  * D("550") / DIV) # Apr: no discount (5 < 8)
            + 32 * (D("10") * D("480") / DIV) # May-Jun1: discount (10 >= 8)
        )
        line_b_rounded = _money_round(line_b_full)

        expected_invoice_total = line_a_rounded + line_b_rounded

        # --- Verify daily cost count ---
        daily_count = InvoiceDailyCost.objects.filter(invoice=invoice).count()
        assert daily_count == 152 * 2  # 152 days × 2 resources

        # --- Spot-check daily costs at price period boundaries (layer 1) ---
        spot_checks = [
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
        assert line_a.total_cost_nok == D("1935.26")
        assert line_b.total_cost_nok == line_b_rounded
        assert line_b.total_cost_nok == D("1284.52")

        # --- Verify invoice total (layer 3) ---
        assert invoice.total == expected_invoice_total
        assert invoice.total == D("3219.78")

        # --- Verify invariant: sum of daily costs ≈ line totals (within tolerance) ---
        daily_sum_a = InvoiceDailyCost.objects.filter(
            invoice=invoice, resource_id=sh_a.pk,
        ).aggregate(total=Sum("daily_cost_nok"))["total"]

        daily_sum_b = InvoiceDailyCost.objects.filter(
            invoice=invoice, resource_id=sh_b.pk,
        ).aggregate(total=Sum("daily_cost_nok"))["total"]

        assert abs(daily_sum_a - line_a_full) < D("0.01")
        assert abs(daily_sum_b - line_b_full) < D("0.01")

    # -----------------------------------------------------------------------
    # SH-13: Two identical resources (aggregation)
    # -----------------------------------------------------------------------
    def test_sh13_two_identical_resources(self, billing_account, price_list):
        """
        SH-13: Two resources with identical quota and pricing.
        Both 10 TB → discount.
        Line A = Line B = 10.96
        Invoice total: 21.92
        """
        ResourcePrice.objects.create(
            price_list=price_list,
            resource_type=ResourcePrice.ResourceType.STORAGE_HOTEL_QUOTA,
            price_nok_per_tb_year=Decimal("500.00"),
            discount_price_nok_per_tb_year=Decimal("400.00"),
            discount_threshold_tb=Decimal("10.00"),
            effective_from=date(2026, 1, 1),
            effective_to=None,
        )
        sh_a = StorageHotel.objects.create(
            name="storage-hotel-alpha",
            filesystem_identifier="fs-sh13-a",
            quota_unit=StorageHotel.QuotaUnit.KB,
            billing_account=billing_account,
            status=StorageHotel.ResourceStatus.ACTIVE,
        )
        sh_b = StorageHotel.objects.create(
            name="storage-hotel-beta",
            filesystem_identifier="fs-sh13-b",
            quota_unit=StorageHotel.QuotaUnit.KB,
            billing_account=billing_account,
            status=StorageHotel.ResourceStatus.ACTIVE,
        )
        StorageHotelDailyQuota.objects.create(
            storage_hotel=sh_a, date=date(2026, 1, 1), quota_raw=10_000_000_000,
        )
        StorageHotelDailyQuota.objects.create(
            storage_hotel=sh_b, date=date(2026, 1, 1), quota_raw=10_000_000_000,
        )

        invoice = generate_invoice(
            billing_account_id=billing_account.pk,
            period_start=date(2026, 1, 1),
            period_end=date(2026, 1, 1),
        )

        D = Decimal
        lines = InvoiceLine.objects.filter(invoice=invoice)
        assert lines.count() == 2

        line_a = lines.get(resource_id=sh_a.pk)
        line_b = lines.get(resource_id=sh_b.pk)

        assert line_a.total_cost_nok == D("10.96")
        assert line_b.total_cost_nok == D("10.96")

        # Invoice total = 2 × line_total for identical resources
        assert invoice.total == 2 * D("10.96")
        assert invoice.total == D("21.92")

    # -----------------------------------------------------------------------
    # SH-14: Year-spanning invoice (non-leap → leap)
    # -----------------------------------------------------------------------
    def test_sh14_year_spanning_nonleap_to_leap(self, billing_account, price_list):
        """
        SH-14: Invoice crosses 2023 (non-leap) to 2024 (leap).
        Dec 30-31 use /365, Jan 1-2 use /366.
        Same total as SH-8 (43.78) but reversed divisor direction.
        """
        ResourcePrice.objects.create(
            price_list=price_list,
            resource_type=ResourcePrice.ResourceType.STORAGE_HOTEL_QUOTA,
            price_nok_per_tb_year=Decimal("500.00"),
            discount_price_nok_per_tb_year=Decimal("400.00"),
            discount_threshold_tb=Decimal("10.00"),
            effective_from=date(2023, 1, 1),
            effective_to=None,
        )
        sh = StorageHotel.objects.create(
            name="storage-hotel-01",
            filesystem_identifier="fs-sh14",
            quota_unit=StorageHotel.QuotaUnit.KB,
            billing_account=billing_account,
            status=StorageHotel.ResourceStatus.ACTIVE,
        )
        _create_quotas(sh, date(2023, 12, 30), date(2024, 1, 2), 10_000_000_000)

        invoice = generate_invoice(
            billing_account_id=billing_account.pk,
            period_start=date(2023, 12, 30),
            period_end=date(2024, 1, 2),
        )

        D = Decimal

        daily_costs = InvoiceDailyCost.objects.filter(
            invoice=invoice,
        ).order_by("date")
        assert daily_costs.count() == 4

        d_nonleap = _db_round(D("10") * D("400") / D("365"))
        d_leap = _db_round(D("10") * D("400") / D("366"))

        assert daily_costs[0].daily_cost_nok == d_nonleap  # 2023-12-30
        assert daily_costs[1].daily_cost_nok == d_nonleap  # 2023-12-31
        assert daily_costs[2].daily_cost_nok == d_leap     # 2024-01-01
        assert daily_costs[3].daily_cost_nok == d_leap     # 2024-01-02

        line = InvoiceLine.objects.get(invoice=invoice)
        full_precision = (
            2 * (D("10") * D("400") / D("365"))
            + 2 * (D("10") * D("400") / D("366"))
        )
        expected_line_total = _money_round(full_precision)
        assert line.total_cost_nok == expected_line_total
        assert line.total_cost_nok == D("43.78")

        assert invoice.total == D("43.78")

    # -----------------------------------------------------------------------
    # SH-15: Resource deleted mid-period
    # -----------------------------------------------------------------------
    def test_sh15_resource_deleted_mid_period(self, billing_account, price_list):
        """
        SH-15: deleted_at = Jan 4 (exclusive). Only Jan 1-3 billable.
        3 days × 10 × 400 / 365 = 32.8767123287671230...
        Line total (rounded): 32.88
        """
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
            filesystem_identifier="fs-sh15",
            quota_unit=StorageHotel.QuotaUnit.KB,
            billing_account=billing_account,
            status=StorageHotel.ResourceStatus.ACTIVE,
            deleted_at=date(2026, 1, 4),  # Exclusive: Jan 4 NOT billable
        )
        _create_quotas(sh, date(2026, 1, 1), date(2026, 1, 5), 10_000_000_000)

        invoice = generate_invoice(
            billing_account_id=billing_account.pk,
            period_start=date(2026, 1, 1),
            period_end=date(2026, 1, 5),
        )

        D = Decimal
        DIV = D("365")

        # Only 3 days billed (Jan 1-3)
        daily_costs = InvoiceDailyCost.objects.filter(invoice=invoice).order_by("date")
        assert daily_costs.count() == 3
        assert daily_costs[0].date == date(2026, 1, 1)
        assert daily_costs[1].date == date(2026, 1, 2)
        assert daily_costs[2].date == date(2026, 1, 3)

        for dc in daily_costs:
            assert dc.daily_cost_nok == _db_round(D("10") * D("400") / DIV)
            assert dc.discount_applied is True

        line = InvoiceLine.objects.get(invoice=invoice)
        full_precision = 3 * (D("10") * D("400") / DIV)
        assert line.total_cost_nok == _money_round(full_precision)
        assert line.total_cost_nok == D("32.88")

        assert invoice.total == D("32.88")

    # -----------------------------------------------------------------------
    # SH-16: Two resources, one deleted mid-period
    # -----------------------------------------------------------------------
    def test_sh16_two_resources_one_deleted(self, billing_account, price_list):
        """
        SH-16: Resource A (active, 5 days), Resource B (deleted_at=Jan 3, 2 days).
        Line A: 5 × 10 × 400 / 365 = 54.79
        Line B: 2 × 10 × 400 / 365 = 21.92
        Invoice total: 76.71
        """
        ResourcePrice.objects.create(
            price_list=price_list,
            resource_type=ResourcePrice.ResourceType.STORAGE_HOTEL_QUOTA,
            price_nok_per_tb_year=Decimal("500.00"),
            discount_price_nok_per_tb_year=Decimal("400.00"),
            discount_threshold_tb=Decimal("10.00"),
            effective_from=date(2026, 1, 1),
            effective_to=None,
        )
        sh_active = StorageHotel.objects.create(
            name="storage-hotel-active",
            filesystem_identifier="fs-sh16-active",
            quota_unit=StorageHotel.QuotaUnit.KB,
            billing_account=billing_account,
            status=StorageHotel.ResourceStatus.ACTIVE,
        )
        sh_deleted = StorageHotel.objects.create(
            name="storage-hotel-deleted",
            filesystem_identifier="fs-sh16-deleted",
            quota_unit=StorageHotel.QuotaUnit.KB,
            billing_account=billing_account,
            status=StorageHotel.ResourceStatus.ACTIVE,
            deleted_at=date(2026, 1, 3),  # Jan 3 excluded
        )
        _create_quotas(sh_active, date(2026, 1, 1), date(2026, 1, 5), 10_000_000_000)
        _create_quotas(sh_deleted, date(2026, 1, 1), date(2026, 1, 5), 10_000_000_000)

        invoice = generate_invoice(
            billing_account_id=billing_account.pk,
            period_start=date(2026, 1, 1),
            period_end=date(2026, 1, 5),
        )

        D = Decimal
        DIV = D("365")

        # Resource A: 5 daily costs
        dc_active = InvoiceDailyCost.objects.filter(
            invoice=invoice, resource_id=sh_active.pk,
        )
        assert dc_active.count() == 5

        # Resource B: 2 daily costs (Jan 1-2 only)
        dc_deleted = InvoiceDailyCost.objects.filter(
            invoice=invoice, resource_id=sh_deleted.pk,
        ).order_by("date")
        assert dc_deleted.count() == 2
        assert dc_deleted[0].date == date(2026, 1, 1)
        assert dc_deleted[1].date == date(2026, 1, 2)

        # Line totals
        line_active = InvoiceLine.objects.get(invoice=invoice, resource_id=sh_active.pk)
        line_deleted = InvoiceLine.objects.get(invoice=invoice, resource_id=sh_deleted.pk)

        full_a = 5 * (D("10") * D("400") / DIV)
        full_b = 2 * (D("10") * D("400") / DIV)

        assert line_active.total_cost_nok == _money_round(full_a)
        assert line_active.total_cost_nok == D("54.79")
        assert line_deleted.total_cost_nok == _money_round(full_b)
        assert line_deleted.total_cost_nok == D("21.92")

        assert invoice.total == D("54.79") + D("21.92")
        assert invoice.total == D("76.71")

    # -----------------------------------------------------------------------
    # SH-17: One-day effective price range
    # -----------------------------------------------------------------------
    def test_sh17_one_day_effective_price(self, billing_account, price_list):
        """
        SH-17: P1 effective Jan 1 only, P2 from Jan 2.
        Day 1: 10 × 400 / 365
        Day 2: 10 × 480 / 365
        Line total (rounded): 24.11
        """
        ResourcePrice.objects.create(
            price_list=price_list,
            resource_type=ResourcePrice.ResourceType.STORAGE_HOTEL_QUOTA,
            price_nok_per_tb_year=Decimal("500.00"),
            discount_price_nok_per_tb_year=Decimal("400.00"),
            discount_threshold_tb=Decimal("10.00"),
            effective_from=date(2026, 1, 1),
            effective_to=date(2026, 1, 1),
        )
        ResourcePrice.objects.create(
            price_list=price_list,
            resource_type=ResourcePrice.ResourceType.STORAGE_HOTEL_QUOTA,
            price_nok_per_tb_year=Decimal("600.00"),
            discount_price_nok_per_tb_year=Decimal("480.00"),
            discount_threshold_tb=Decimal("10.00"),
            effective_from=date(2026, 1, 2),
            effective_to=None,
        )
        sh = StorageHotel.objects.create(
            name="storage-hotel-01",
            filesystem_identifier="fs-sh17",
            quota_unit=StorageHotel.QuotaUnit.KB,
            billing_account=billing_account,
            status=StorageHotel.ResourceStatus.ACTIVE,
        )
        _create_quotas(sh, date(2026, 1, 1), date(2026, 1, 2), 10_000_000_000)

        invoice = generate_invoice(
            billing_account_id=billing_account.pk,
            period_start=date(2026, 1, 1),
            period_end=date(2026, 1, 2),
        )

        D = Decimal
        DIV = D("365")

        daily_costs = InvoiceDailyCost.objects.filter(
            invoice=invoice,
        ).order_by("date")
        assert daily_costs.count() == 2

        # P1 day
        assert daily_costs[0].daily_cost_nok == _db_round(D("10") * D("400") / DIV)
        assert daily_costs[0].price_used_nok_per_tb_year == D("400.00")
        # P2 day
        assert daily_costs[1].daily_cost_nok == _db_round(D("10") * D("480") / DIV)
        assert daily_costs[1].price_used_nok_per_tb_year == D("480.00")

        line = InvoiceLine.objects.get(invoice=invoice)
        full_precision = (
            D("10") * D("400") / DIV
            + D("10") * D("480") / DIV
        )
        assert line.total_cost_nok == _money_round(full_precision)
        assert line.total_cost_nok == D("24.11")

        assert invoice.total == D("24.11")


# ===========================================================================
# Failure Test Categories (F1–F4)
# ===========================================================================


@pytest.mark.django_db
class TestStorageHotelTotalFailuresF1:
    """F1: Input validation — reject invalid generation requests."""

    def test_f1_1_period_start_after_period_end(self, billing_account, price_list):
        """F1-1: period_start > period_end raises InvoiceGenerationError."""
        StorageHotel.objects.create(
            name="sh-f1-1",
            filesystem_identifier="fs-f1-1",
            quota_unit=StorageHotel.QuotaUnit.KB,
            billing_account=billing_account,
            status=StorageHotel.ResourceStatus.ACTIVE,
        )

        invoice_count_before = Invoice.objects.count()

        with pytest.raises(InvoiceGenerationError, match="period_start"):
            generate_invoice(
                billing_account_id=billing_account.pk,
                period_start=date(2026, 1, 5),
                period_end=date(2026, 1, 1),
            )

        assert Invoice.objects.count() == invoice_count_before
        assert InvoiceDailyCost.objects.count() == 0
        assert InvoiceLine.objects.count() == 0

    def test_f1_2_no_billable_resources(self, billing_account, price_list):
        """F1-2: Account exists but has no resources at all."""
        invoice_count_before = Invoice.objects.count()

        with pytest.raises(InvoiceGenerationError, match="No billable resources"):
            generate_invoice(
                billing_account_id=billing_account.pk,
                period_start=date(2026, 1, 1),
                period_end=date(2026, 1, 1),
            )

        assert Invoice.objects.count() == invoice_count_before
        assert InvoiceDailyCost.objects.count() == 0
        assert InvoiceLine.objects.count() == 0

    def test_f1_3_all_resources_retired(self, billing_account, price_list):
        """F1-3: All resources on account are RETIRED."""
        StorageHotel.objects.create(
            name="sh-retired",
            filesystem_identifier="fs-f1-3",
            quota_unit=StorageHotel.QuotaUnit.KB,
            billing_account=billing_account,
            status=StorageHotel.ResourceStatus.RETIRED,
        )

        invoice_count_before = Invoice.objects.count()

        with pytest.raises(InvoiceGenerationError, match="No billable resources"):
            generate_invoice(
                billing_account_id=billing_account.pk,
                period_start=date(2026, 1, 1),
                period_end=date(2026, 1, 1),
            )

        assert Invoice.objects.count() == invoice_count_before
        assert InvoiceDailyCost.objects.count() == 0
        assert InvoiceLine.objects.count() == 0

    def test_f1_4_all_resources_unassigned(self, billing_account, price_list):
        """F1-4: All resources are UNASSIGNED — no ACTIVE resources pass filter."""
        StorageHotel.objects.create(
            name="sh-unassigned",
            filesystem_identifier="fs-f1-4",
            quota_unit=StorageHotel.QuotaUnit.KB,
            billing_account=billing_account,
            status=StorageHotel.ResourceStatus.UNASSIGNED,
        )

        invoice_count_before = Invoice.objects.count()

        with pytest.raises(InvoiceGenerationError, match="No billable resources"):
            generate_invoice(
                billing_account_id=billing_account.pk,
                period_start=date(2026, 1, 1),
                period_end=date(2026, 1, 1),
            )

        assert Invoice.objects.count() == invoice_count_before
        assert InvoiceDailyCost.objects.count() == 0
        assert InvoiceLine.objects.count() == 0


@pytest.mark.django_db
class TestStorageHotelTotalFailuresF2:
    """F2: Missing price — verify clean failure for incomplete pricing."""

    def test_f2_1_no_price_exists(self, billing_account, price_list):
        """F2-1: No price row at all for STORAGE_HOTEL_QUOTA."""
        sh = StorageHotel.objects.create(
            name="sh-f2-1",
            filesystem_identifier="fs-f2-1",
            quota_unit=StorageHotel.QuotaUnit.KB,
            billing_account=billing_account,
            status=StorageHotel.ResourceStatus.ACTIVE,
        )
        StorageHotelDailyQuota.objects.create(
            storage_hotel=sh, date=date(2026, 1, 1), quota_raw=10_000_000_000,
        )

        invoice_count_before = Invoice.objects.count()

        with pytest.raises(MissingPriceError):
            generate_invoice(
                billing_account_id=billing_account.pk,
                period_start=date(2026, 1, 1),
                period_end=date(2026, 1, 1),
            )

        assert Invoice.objects.count() == invoice_count_before
        assert InvoiceDailyCost.objects.count() == 0
        assert InvoiceLine.objects.count() == 0

    def test_f2_2_price_does_not_cover_full_period(self, billing_account, price_list):
        """F2-2: Price Jan 1-15, billing period Jan 1-31 — Jan 16 has no price."""
        ResourcePrice.objects.create(
            price_list=price_list,
            resource_type=ResourcePrice.ResourceType.STORAGE_HOTEL_QUOTA,
            price_nok_per_tb_year=Decimal("500.00"),
            discount_price_nok_per_tb_year=Decimal("400.00"),
            discount_threshold_tb=Decimal("10.00"),
            effective_from=date(2026, 1, 1),
            effective_to=date(2026, 1, 15),
        )
        sh = StorageHotel.objects.create(
            name="sh-f2-2",
            filesystem_identifier="fs-f2-2",
            quota_unit=StorageHotel.QuotaUnit.KB,
            billing_account=billing_account,
            status=StorageHotel.ResourceStatus.ACTIVE,
        )
        _create_quotas(sh, date(2026, 1, 1), date(2026, 1, 31), 10_000_000_000)

        invoice_count_before = Invoice.objects.count()

        with pytest.raises(MissingPriceError):
            generate_invoice(
                billing_account_id=billing_account.pk,
                period_start=date(2026, 1, 1),
                period_end=date(2026, 1, 31),
            )

        assert Invoice.objects.count() == invoice_count_before
        assert InvoiceDailyCost.objects.count() == 0
        assert InvoiceLine.objects.count() == 0

    def test_f2_3_gap_between_price_periods(self, billing_account, price_list):
        """F2-3: P1 ends Jan 15, P2 starts Jan 17 — Jan 16 has no price."""
        ResourcePrice.objects.create(
            price_list=price_list,
            resource_type=ResourcePrice.ResourceType.STORAGE_HOTEL_QUOTA,
            price_nok_per_tb_year=Decimal("500.00"),
            discount_price_nok_per_tb_year=Decimal("400.00"),
            discount_threshold_tb=Decimal("10.00"),
            effective_from=date(2026, 1, 1),
            effective_to=date(2026, 1, 15),
        )
        ResourcePrice.objects.create(
            price_list=price_list,
            resource_type=ResourcePrice.ResourceType.STORAGE_HOTEL_QUOTA,
            price_nok_per_tb_year=Decimal("600.00"),
            discount_price_nok_per_tb_year=Decimal("500.00"),
            discount_threshold_tb=Decimal("10.00"),
            effective_from=date(2026, 1, 17),
            effective_to=None,
        )
        sh = StorageHotel.objects.create(
            name="sh-f2-3",
            filesystem_identifier="fs-f2-3",
            quota_unit=StorageHotel.QuotaUnit.KB,
            billing_account=billing_account,
            status=StorageHotel.ResourceStatus.ACTIVE,
        )
        _create_quotas(sh, date(2026, 1, 1), date(2026, 1, 20), 10_000_000_000)

        invoice_count_before = Invoice.objects.count()

        with pytest.raises(MissingPriceError):
            generate_invoice(
                billing_account_id=billing_account.pk,
                period_start=date(2026, 1, 1),
                period_end=date(2026, 1, 20),
            )

        assert Invoice.objects.count() == invoice_count_before
        assert InvoiceDailyCost.objects.count() == 0
        assert InvoiceLine.objects.count() == 0

    def test_f2_4_price_starts_after_billing_period(self, billing_account, price_list):
        """F2-4: Price effective from Feb 1, billing period is January."""
        ResourcePrice.objects.create(
            price_list=price_list,
            resource_type=ResourcePrice.ResourceType.STORAGE_HOTEL_QUOTA,
            price_nok_per_tb_year=Decimal("500.00"),
            discount_price_nok_per_tb_year=Decimal("400.00"),
            discount_threshold_tb=Decimal("10.00"),
            effective_from=date(2026, 2, 1),
            effective_to=None,
        )
        sh = StorageHotel.objects.create(
            name="sh-f2-4",
            filesystem_identifier="fs-f2-4",
            quota_unit=StorageHotel.QuotaUnit.KB,
            billing_account=billing_account,
            status=StorageHotel.ResourceStatus.ACTIVE,
        )
        _create_quotas(sh, date(2026, 1, 1), date(2026, 1, 31), 10_000_000_000)

        invoice_count_before = Invoice.objects.count()

        with pytest.raises(MissingPriceError):
            generate_invoice(
                billing_account_id=billing_account.pk,
                period_start=date(2026, 1, 1),
                period_end=date(2026, 1, 31),
            )

        assert Invoice.objects.count() == invoice_count_before
        assert InvoiceDailyCost.objects.count() == 0
        assert InvoiceLine.objects.count() == 0

    def test_f2_5_price_ended_before_billing_period(self, billing_account, price_list):
        """F2-5: Price effective_to Dec 31 2025, billing period starts Jan 1 2026."""
        ResourcePrice.objects.create(
            price_list=price_list,
            resource_type=ResourcePrice.ResourceType.STORAGE_HOTEL_QUOTA,
            price_nok_per_tb_year=Decimal("500.00"),
            discount_price_nok_per_tb_year=Decimal("400.00"),
            discount_threshold_tb=Decimal("10.00"),
            effective_from=date(2025, 1, 1),
            effective_to=date(2025, 12, 31),
        )
        sh = StorageHotel.objects.create(
            name="sh-f2-5",
            filesystem_identifier="fs-f2-5",
            quota_unit=StorageHotel.QuotaUnit.KB,
            billing_account=billing_account,
            status=StorageHotel.ResourceStatus.ACTIVE,
        )
        _create_quotas(sh, date(2026, 1, 1), date(2026, 1, 5), 10_000_000_000)

        invoice_count_before = Invoice.objects.count()

        with pytest.raises(MissingPriceError):
            generate_invoice(
                billing_account_id=billing_account.pk,
                period_start=date(2026, 1, 1),
                period_end=date(2026, 1, 5),
            )

        assert Invoice.objects.count() == invoice_count_before
        assert InvoiceDailyCost.objects.count() == 0
        assert InvoiceLine.objects.count() == 0


@pytest.mark.django_db
class TestStorageHotelTotalFailuresF3:
    """F3: Missing quota data — verify failure in default mode and autofill edge cases."""

    def test_f3_1_one_missing_day(self, billing_account, price_list):
        """F3-1: Day 2 of 3 is missing, default mode raises MissingQuotaDaysError."""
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
            name="sh-f3-1",
            filesystem_identifier="fs-f3-1",
            quota_unit=StorageHotel.QuotaUnit.KB,
            billing_account=billing_account,
            status=StorageHotel.ResourceStatus.ACTIVE,
        )
        # Day 1 and Day 3 present, Day 2 missing
        StorageHotelDailyQuota.objects.create(
            storage_hotel=sh, date=date(2026, 1, 1), quota_raw=10_000_000_000,
        )
        StorageHotelDailyQuota.objects.create(
            storage_hotel=sh, date=date(2026, 1, 3), quota_raw=10_000_000_000,
        )

        invoice_count_before = Invoice.objects.count()

        with pytest.raises(MissingQuotaDaysError) as exc_info:
            generate_invoice(
                billing_account_id=billing_account.pk,
                period_start=date(2026, 1, 1),
                period_end=date(2026, 1, 3),
            )

        # Exception contains the resource and missing days
        assert sh.pk in exc_info.value.missing_by_resource

        assert Invoice.objects.count() == invoice_count_before
        assert InvoiceDailyCost.objects.count() == 0
        assert InvoiceLine.objects.count() == 0

    def test_f3_2_all_days_missing(self, billing_account, price_list):
        """F3-2: Resource exists but has zero quota snapshots."""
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
            name="sh-f3-2",
            filesystem_identifier="fs-f3-2",
            quota_unit=StorageHotel.QuotaUnit.KB,
            billing_account=billing_account,
            status=StorageHotel.ResourceStatus.ACTIVE,
        )
        # No quotas at all

        invoice_count_before = Invoice.objects.count()

        with pytest.raises(MissingQuotaDaysError) as exc_info:
            generate_invoice(
                billing_account_id=billing_account.pk,
                period_start=date(2026, 1, 1),
                period_end=date(2026, 1, 3),
            )

        assert sh.pk in exc_info.value.missing_by_resource

        assert Invoice.objects.count() == invoice_count_before
        assert InvoiceDailyCost.objects.count() == 0
        assert InvoiceLine.objects.count() == 0

    def test_f3_3_autofill_no_prior_quota(self, billing_account, price_list):
        """F3-3: Autofill enabled, no prior quota exists — no snapshot to carry forward."""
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
            name="sh-f3-3",
            filesystem_identifier="fs-f3-3",
            quota_unit=StorageHotel.QuotaUnit.KB,
            billing_account=billing_account,
            status=StorageHotel.ResourceStatus.ACTIVE,
        )
        # No quota before period_start AND none within period

        invoice_count_before = Invoice.objects.count()

        with pytest.raises(MissingQuotaDaysError):
            generate_invoice(
                billing_account_id=billing_account.pk,
                period_start=date(2026, 1, 1),
                period_end=date(2026, 1, 1),
                autofill_missing_days=True,
            )

        assert Invoice.objects.count() == invoice_count_before
        assert InvoiceDailyCost.objects.count() == 0
        assert InvoiceLine.objects.count() == 0

    def test_f3_4_autofill_multi_resource_partial_fail(self, billing_account, price_list):
        """F3-4: Resource A has prior quota (OK), Resource B has none (fails whole invoice)."""
        ResourcePrice.objects.create(
            price_list=price_list,
            resource_type=ResourcePrice.ResourceType.STORAGE_HOTEL_QUOTA,
            price_nok_per_tb_year=Decimal("500.00"),
            discount_price_nok_per_tb_year=Decimal("400.00"),
            discount_threshold_tb=Decimal("10.00"),
            effective_from=date(2026, 1, 1),
            effective_to=None,
        )
        sh_a = StorageHotel.objects.create(
            name="sh-f3-4-a",
            filesystem_identifier="fs-f3-4-a",
            quota_unit=StorageHotel.QuotaUnit.KB,
            billing_account=billing_account,
            status=StorageHotel.ResourceStatus.ACTIVE,
        )
        sh_b = StorageHotel.objects.create(
            name="sh-f3-4-b",
            filesystem_identifier="fs-f3-4-b",
            quota_unit=StorageHotel.QuotaUnit.KB,
            billing_account=billing_account,
            status=StorageHotel.ResourceStatus.ACTIVE,
        )
        # Resource A has prior quota (before period start) — can autofill
        StorageHotelDailyQuota.objects.create(
            storage_hotel=sh_a, date=date(2025, 12, 31), quota_raw=10_000_000_000,
        )
        # Resource B has NO quota at all — autofill cannot help

        invoice_count_before = Invoice.objects.count()

        with pytest.raises(MissingQuotaDaysError) as exc_info:
            generate_invoice(
                billing_account_id=billing_account.pk,
                period_start=date(2026, 1, 1),
                period_end=date(2026, 1, 1),
                autofill_missing_days=True,
            )

        # Resource B should be in the missing dict
        assert sh_b.pk in exc_info.value.missing_by_resource

        assert Invoice.objects.count() == invoice_count_before
        assert InvoiceDailyCost.objects.count() == 0
        assert InvoiceLine.objects.count() == 0

    def test_f3_5_multi_resource_one_has_missing_days(self, billing_account, price_list):
        """F3-5: Resource A is complete, Resource B is missing — whole invoice fails."""
        ResourcePrice.objects.create(
            price_list=price_list,
            resource_type=ResourcePrice.ResourceType.STORAGE_HOTEL_QUOTA,
            price_nok_per_tb_year=Decimal("500.00"),
            discount_price_nok_per_tb_year=Decimal("400.00"),
            discount_threshold_tb=Decimal("10.00"),
            effective_from=date(2026, 1, 1),
            effective_to=None,
        )
        sh_a = StorageHotel.objects.create(
            name="sh-f3-5-a",
            filesystem_identifier="fs-f3-5-a",
            quota_unit=StorageHotel.QuotaUnit.KB,
            billing_account=billing_account,
            status=StorageHotel.ResourceStatus.ACTIVE,
        )
        sh_b = StorageHotel.objects.create(
            name="sh-f3-5-b",
            filesystem_identifier="fs-f3-5-b",
            quota_unit=StorageHotel.QuotaUnit.KB,
            billing_account=billing_account,
            status=StorageHotel.ResourceStatus.ACTIVE,
        )
        # Resource A: complete
        _create_quotas(sh_a, date(2026, 1, 1), date(2026, 1, 3), 10_000_000_000)
        # Resource B: only day 1
        StorageHotelDailyQuota.objects.create(
            storage_hotel=sh_b, date=date(2026, 1, 1), quota_raw=10_000_000_000,
        )

        invoice_count_before = Invoice.objects.count()

        with pytest.raises(MissingQuotaDaysError) as exc_info:
            generate_invoice(
                billing_account_id=billing_account.pk,
                period_start=date(2026, 1, 1),
                period_end=date(2026, 1, 3),
            )

        assert sh_b.pk in exc_info.value.missing_by_resource

        assert Invoice.objects.count() == invoice_count_before
        assert InvoiceDailyCost.objects.count() == 0
        assert InvoiceLine.objects.count() == 0


@pytest.mark.django_db
class TestStorageHotelTotalFailuresF4:
    """F4: Expected non-failures — force mode and autofill produce valid invoices."""

    def test_f4_1_force_mode_missing_days(self, billing_account, price_list):
        """F4-1: Missing days with force=True — invoice created with metadata."""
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
            name="sh-f4-1",
            filesystem_identifier="fs-f4-1",
            quota_unit=StorageHotel.QuotaUnit.KB,
            billing_account=billing_account,
            status=StorageHotel.ResourceStatus.ACTIVE,
        )
        # Only provide day 1 of 3
        StorageHotelDailyQuota.objects.create(
            storage_hotel=sh, date=date(2026, 1, 1), quota_raw=10_000_000_000,
        )

        invoice = generate_invoice(
            billing_account_id=billing_account.pk,
            period_start=date(2026, 1, 1),
            period_end=date(2026, 1, 3),
            force=True,
        )

        assert invoice.pk is not None
        assert invoice.metadata.get("force_used") is True
        assert str(sh.pk) in invoice.metadata.get("missing_days", {})

        # Only day 1 was billed
        assert InvoiceDailyCost.objects.filter(invoice=invoice).count() == 1
        assert InvoiceLine.objects.filter(invoice=invoice).count() == 1

        # Invoice total should reflect only the billed day
        D = Decimal
        daily_cost = D("10") * D("400") / D("365")
        assert invoice.total == _money_round(daily_cost)

    def test_f4_2_force_plus_autofill(self, billing_account, price_list):
        """F4-2: force + autofill — autofill fills what it can, force covers the rest."""
        ResourcePrice.objects.create(
            price_list=price_list,
            resource_type=ResourcePrice.ResourceType.STORAGE_HOTEL_QUOTA,
            price_nok_per_tb_year=Decimal("500.00"),
            discount_price_nok_per_tb_year=Decimal("400.00"),
            discount_threshold_tb=Decimal("10.00"),
            effective_from=date(2026, 1, 1),
            effective_to=None,
        )
        sh_a = StorageHotel.objects.create(
            name="sh-f4-2-a",
            filesystem_identifier="fs-f4-2-a",
            quota_unit=StorageHotel.QuotaUnit.KB,
            billing_account=billing_account,
            status=StorageHotel.ResourceStatus.ACTIVE,
        )
        sh_b = StorageHotel.objects.create(
            name="sh-f4-2-b",
            filesystem_identifier="fs-f4-2-b",
            quota_unit=StorageHotel.QuotaUnit.KB,
            billing_account=billing_account,
            status=StorageHotel.ResourceStatus.ACTIVE,
        )
        # Resource A: has day 1 quota — autofill can carry forward to day 2
        StorageHotelDailyQuota.objects.create(
            storage_hotel=sh_a, date=date(2026, 1, 1), quota_raw=10_000_000_000,
        )
        # Resource B: no quota at all — autofill can't help, force skips

        invoice = generate_invoice(
            billing_account_id=billing_account.pk,
            period_start=date(2026, 1, 1),
            period_end=date(2026, 1, 2),
            force=True,
            autofill_missing_days=True,
        )

        assert invoice.pk is not None
        assert invoice.metadata.get("autofill_used") is True
        assert invoice.metadata.get("force_used") is True

        # Resource A: 2 days (day 1 real, day 2 autofilled)
        dc_a = InvoiceDailyCost.objects.filter(
            invoice=invoice, resource_id=sh_a.pk,
        )
        assert dc_a.count() == 2

        # Resource B: 0 days (force skipped)
        dc_b = InvoiceDailyCost.objects.filter(
            invoice=invoice, resource_id=sh_b.pk,
        )
        assert dc_b.count() == 0

    def test_f4_3_autofill_succeeds_all_days(self, billing_account, price_list):
        """F4-3: Autofill fills all missing days from prior quota — no errors."""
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
            name="sh-f4-3",
            filesystem_identifier="fs-f4-3",
            quota_unit=StorageHotel.QuotaUnit.KB,
            billing_account=billing_account,
            status=StorageHotel.ResourceStatus.ACTIVE,
        )
        # Prior quota before period
        StorageHotelDailyQuota.objects.create(
            storage_hotel=sh, date=date(2025, 12, 31), quota_raw=10_000_000_000,
        )

        invoice = generate_invoice(
            billing_account_id=billing_account.pk,
            period_start=date(2026, 1, 1),
            period_end=date(2026, 1, 3),
            autofill_missing_days=True,
        )

        assert invoice.pk is not None
        assert invoice.metadata.get("autofill_used") is True
        # No force_used since autofill handled everything
        assert invoice.metadata.get("force_used") is None

        # All 3 days filled via autofill
        daily_costs = InvoiceDailyCost.objects.filter(invoice=invoice)
        assert daily_costs.count() == 3
        for dc in daily_costs:
            assert dc.quota_raw == 10_000_000_000  # carried forward

        # Verify totals
        D = Decimal
        full_precision = 3 * (D("10") * D("400") / D("365"))
        line = InvoiceLine.objects.get(invoice=invoice)
        assert line.total_cost_nok == _money_round(full_precision)
        assert invoice.total == _money_round(full_precision)
