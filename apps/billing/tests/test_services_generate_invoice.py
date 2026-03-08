import pytest
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

DB_PRECISION = Decimal("0.0000000001")  # 10 decimal places to match DB field


def _db_round(value: Decimal) -> Decimal:
    return value.quantize(DB_PRECISION, rounding=ROUND_HALF_UP)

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


@pytest.fixture
def price_list(db):
    return PriceList.objects.create(name="Standard")


@pytest.fixture
def billing_account(db, price_list):
    return BillingAccount.objects.create(
        name="Test Account",
        org_identifier="TEST-001",
        price_list=price_list,
    )


@pytest.fixture
def storage_hotel(db, billing_account):
    return StorageHotel.objects.create(
        name="storage-hotel-01",
        filesystem_identifier="fs-001",
        quota_unit=StorageHotel.QuotaUnit.KB,
        billing_account=billing_account,
        status=StorageHotel.ResourceStatus.ACTIVE,
    )


@pytest.fixture
def standard_price(db, price_list):
    return ResourcePrice.objects.create(
        price_list=price_list,
        resource_type=ResourcePrice.ResourceType.STORAGE_HOTEL_QUOTA,
        price_nok_per_tb_year=Decimal("500.00"),
        discount_price_nok_per_tb_year=Decimal("400.00"),
        discount_threshold_tb=Decimal("10.00"),
        effective_from=date(2026, 1, 1),
        effective_to=None,
    )


def _create_quotas(storage_hotel, start, end, quota_raw):
    """Helper to create daily quotas for a range."""
    from datetime import timedelta

    current = start
    while current <= end:
        StorageHotelDailyQuota.objects.create(
            storage_hotel=storage_hotel,
            date=current,
            quota_raw=quota_raw,
        )
        current += timedelta(days=1)


class TestGenerateInvoiceBasic:
    def test_simple_one_day(self, billing_account, storage_hotel, standard_price):
        StorageHotelDailyQuota.objects.create(
            storage_hotel=storage_hotel,
            date=date(2026, 1, 1),
            quota_raw=10_000_000_000,  # 10 TB in KB
        )
        invoice = generate_invoice(
            billing_account_id=billing_account.pk,
            period_start=date(2026, 1, 1),
            period_end=date(2026, 1, 1),
        )
        assert invoice.status == Invoice.InvoiceStatus.DRAFT
        assert invoice.period_start == date(2026, 1, 1)
        assert invoice.period_end == date(2026, 1, 1)

        # 10 TB >= 10 TB threshold -> discount price
        # daily_cost = 10 * 400 / 365
        expected = _db_round(Decimal("10") * Decimal("400") / Decimal("365"))
        daily = InvoiceDailyCost.objects.get(invoice=invoice)
        assert daily.quota_tb == Decimal("10")
        assert daily.discount_applied is True
        assert daily.daily_cost_nok == expected

    def test_no_discount_below_threshold(self, billing_account, storage_hotel, standard_price):
        StorageHotelDailyQuota.objects.create(
            storage_hotel=storage_hotel,
            date=date(2026, 1, 1),
            quota_raw=9_000_000_000,  # 9 TB
        )
        invoice = generate_invoice(
            billing_account_id=billing_account.pk,
            period_start=date(2026, 1, 1),
            period_end=date(2026, 1, 1),
        )
        daily = InvoiceDailyCost.objects.get(invoice=invoice)
        expected = _db_round(Decimal("9") * Decimal("500") / Decimal("365"))
        assert daily.discount_applied is False
        assert daily.daily_cost_nok == expected

    def test_three_day_invoice_with_discount_transition(self, billing_account, storage_hotel, standard_price):
        """Day 1: 9TB (no discount), Day 2-3: 10TB (discount)."""
        StorageHotelDailyQuota.objects.create(
            storage_hotel=storage_hotel, date=date(2026, 1, 1), quota_raw=9_000_000_000,
        )
        StorageHotelDailyQuota.objects.create(
            storage_hotel=storage_hotel, date=date(2026, 1, 2), quota_raw=10_000_000_000,
        )
        StorageHotelDailyQuota.objects.create(
            storage_hotel=storage_hotel, date=date(2026, 1, 3), quota_raw=10_000_000_000,
        )

        invoice = generate_invoice(
            billing_account_id=billing_account.pk,
            period_start=date(2026, 1, 1),
            period_end=date(2026, 1, 3),
        )

        daily_costs = InvoiceDailyCost.objects.filter(invoice=invoice).order_by("date")
        assert daily_costs.count() == 3

        d1, d2, d3 = daily_costs

        assert d1.discount_applied is False
        assert d2.discount_applied is True
        assert d3.discount_applied is True

        # Line totals are now rounded to 2 decimal places
        full_precision_total = (
            Decimal("9") * Decimal("500") / Decimal("365")
            + Decimal("10") * Decimal("400") / Decimal("365")
            + Decimal("10") * Decimal("400") / Decimal("365")
        )
        expected_total = full_precision_total.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        line = InvoiceLine.objects.get(invoice=invoice)
        assert line.total_cost_nok == expected_total

    def test_full_month_invoice(self, billing_account, storage_hotel, standard_price):
        _create_quotas(storage_hotel, date(2026, 1, 1), date(2026, 1, 31), 10_000_000_000)
        invoice = generate_invoice(
            billing_account_id=billing_account.pk,
            period_start=date(2026, 1, 1),
            period_end=date(2026, 1, 31),
        )
        assert InvoiceDailyCost.objects.filter(invoice=invoice).count() == 31
        assert InvoiceLine.objects.filter(invoice=invoice).count() == 1


class TestGenerateInvoicePricing:
    def test_price_change_mid_period(self, billing_account, storage_hotel, price_list):
        """Two price periods: Jan 1-15 at 500, Jan 16+ at 600."""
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
            effective_from=date(2026, 1, 16),
            effective_to=None,
        )

        # 9 TB (no discount) for 2 days
        StorageHotelDailyQuota.objects.create(
            storage_hotel=storage_hotel, date=date(2026, 1, 15), quota_raw=9_000_000_000,
        )
        StorageHotelDailyQuota.objects.create(
            storage_hotel=storage_hotel, date=date(2026, 1, 16), quota_raw=9_000_000_000,
        )

        invoice = generate_invoice(
            billing_account_id=billing_account.pk,
            period_start=date(2026, 1, 15),
            period_end=date(2026, 1, 16),
        )

        costs = InvoiceDailyCost.objects.filter(invoice=invoice).order_by("date")
        assert costs[0].price_used_nok_per_tb_year == Decimal("500.00")
        assert costs[1].price_used_nok_per_tb_year == Decimal("600.00")

    def test_missing_price_fails(self, billing_account, storage_hotel):
        StorageHotelDailyQuota.objects.create(
            storage_hotel=storage_hotel, date=date(2026, 1, 1), quota_raw=10_000_000_000,
        )
        with pytest.raises(MissingPriceError):
            generate_invoice(
                billing_account_id=billing_account.pk,
                period_start=date(2026, 1, 1),
                period_end=date(2026, 1, 1),
            )


class TestGenerateInvoiceUnitConversion:
    def test_kb_conversion(self, billing_account, standard_price):
        sh = StorageHotel.objects.create(
            name="kb-hotel",
            filesystem_identifier="fs-kb",
            quota_unit=StorageHotel.QuotaUnit.KB,
            billing_account=billing_account,
            status=StorageHotel.ResourceStatus.ACTIVE,
        )
        StorageHotelDailyQuota.objects.create(
            storage_hotel=sh, date=date(2026, 1, 1), quota_raw=1_000_000_000,
        )
        invoice = generate_invoice(
            billing_account_id=billing_account.pk,
            period_start=date(2026, 1, 1),
            period_end=date(2026, 1, 1),
        )
        daily = InvoiceDailyCost.objects.get(invoice=invoice)
        assert daily.quota_tb == Decimal("1")

    def test_kib_conversion(self, billing_account, standard_price):
        sh = StorageHotel.objects.create(
            name="kib-hotel",
            filesystem_identifier="fs-kib",
            quota_unit=StorageHotel.QuotaUnit.KIB,
            billing_account=billing_account,
            status=StorageHotel.ResourceStatus.ACTIVE,
        )
        StorageHotelDailyQuota.objects.create(
            storage_hotel=sh, date=date(2026, 1, 1), quota_raw=976_562_500,
        )
        invoice = generate_invoice(
            billing_account_id=billing_account.pk,
            period_start=date(2026, 1, 1),
            period_end=date(2026, 1, 1),
        )
        daily = InvoiceDailyCost.objects.get(invoice=invoice)
        assert daily.quota_tb == Decimal("1")


class TestGenerateInvoiceLeapYear:
    def test_non_leap_year_divisor(self, billing_account, storage_hotel, standard_price):
        StorageHotelDailyQuota.objects.create(
            storage_hotel=storage_hotel, date=date(2026, 6, 15), quota_raw=10_000_000_000,
        )
        invoice = generate_invoice(
            billing_account_id=billing_account.pk,
            period_start=date(2026, 6, 15),
            period_end=date(2026, 6, 15),
        )
        daily = InvoiceDailyCost.objects.get(invoice=invoice)
        expected = _db_round(Decimal("10") * Decimal("400") / Decimal("365"))
        assert daily.daily_cost_nok == expected

    def test_leap_year_divisor(self, billing_account, storage_hotel, price_list):
        ResourcePrice.objects.create(
            price_list=price_list,
            resource_type=ResourcePrice.ResourceType.STORAGE_HOTEL_QUOTA,
            price_nok_per_tb_year=Decimal("500.00"),
            discount_price_nok_per_tb_year=Decimal("400.00"),
            discount_threshold_tb=Decimal("10.00"),
            effective_from=date(2024, 1, 1),
            effective_to=None,
        )
        StorageHotelDailyQuota.objects.create(
            storage_hotel=storage_hotel, date=date(2024, 6, 15), quota_raw=10_000_000_000,
        )
        invoice = generate_invoice(
            billing_account_id=billing_account.pk,
            period_start=date(2024, 6, 15),
            period_end=date(2024, 6, 15),
        )
        daily = InvoiceDailyCost.objects.get(invoice=invoice)
        expected = _db_round(Decimal("10") * Decimal("400") / Decimal("366"))
        assert daily.daily_cost_nok == expected


class TestGenerateInvoiceMissingData:
    def test_missing_days_fail_by_default(self, billing_account, storage_hotel, standard_price):
        # Only provide day 1, not day 2
        StorageHotelDailyQuota.objects.create(
            storage_hotel=storage_hotel, date=date(2026, 1, 1), quota_raw=10_000_000_000,
        )
        with pytest.raises(MissingQuotaDaysError) as exc_info:
            generate_invoice(
                billing_account_id=billing_account.pk,
                period_start=date(2026, 1, 1),
                period_end=date(2026, 1, 2),
            )
        assert storage_hotel.pk in exc_info.value.missing_by_resource

    def test_autofill_carries_forward(self, billing_account, storage_hotel, standard_price):
        # Day before period has quota, day 1 has quota, day 2 is missing
        StorageHotelDailyQuota.objects.create(
            storage_hotel=storage_hotel, date=date(2026, 1, 1), quota_raw=10_000_000_000,
        )
        invoice = generate_invoice(
            billing_account_id=billing_account.pk,
            period_start=date(2026, 1, 1),
            period_end=date(2026, 1, 2),
            autofill_missing_days=True,
        )
        costs = InvoiceDailyCost.objects.filter(invoice=invoice).order_by("date")
        assert costs.count() == 2
        assert costs[0].quota_raw == 10_000_000_000
        assert costs[1].quota_raw == 10_000_000_000  # carried forward

    def test_autofill_with_no_prior_quota_fails(self, billing_account, standard_price):
        sh = StorageHotel.objects.create(
            name="new-hotel",
            filesystem_identifier="fs-new",
            quota_unit=StorageHotel.QuotaUnit.KB,
            billing_account=billing_account,
            status=StorageHotel.ResourceStatus.ACTIVE,
        )
        # No quota at all
        with pytest.raises(MissingQuotaDaysError):
            generate_invoice(
                billing_account_id=billing_account.pk,
                period_start=date(2026, 1, 1),
                period_end=date(2026, 1, 1),
                autofill_missing_days=True,
            )

    def test_force_allows_missing_days(self, billing_account, storage_hotel, standard_price):
        # Only provide day 1
        StorageHotelDailyQuota.objects.create(
            storage_hotel=storage_hotel, date=date(2026, 1, 1), quota_raw=10_000_000_000,
        )
        invoice = generate_invoice(
            billing_account_id=billing_account.pk,
            period_start=date(2026, 1, 1),
            period_end=date(2026, 1, 2),
            force=True,
        )
        # Day 2 is missing but force=True allows it
        assert invoice.metadata.get("force_used") is True
        costs = InvoiceDailyCost.objects.filter(invoice=invoice)
        assert costs.count() == 1  # Only day 1

    def test_force_plus_autofill_autofill_takes_priority(self, billing_account, storage_hotel, standard_price):
        StorageHotelDailyQuota.objects.create(
            storage_hotel=storage_hotel, date=date(2026, 1, 1), quota_raw=10_000_000_000,
        )
        invoice = generate_invoice(
            billing_account_id=billing_account.pk,
            period_start=date(2026, 1, 1),
            period_end=date(2026, 1, 2),
            force=True,
            autofill_missing_days=True,
        )
        costs = InvoiceDailyCost.objects.filter(invoice=invoice).order_by("date")
        assert costs.count() == 2  # Autofill fills day 2
        assert invoice.metadata.get("autofill_used") is True


class TestGenerateInvoiceResourceLifecycle:
    def test_deleted_at_exclusive(self, billing_account, standard_price):
        """deleted_at day is NOT billable."""
        sh = StorageHotel.objects.create(
            name="deleted-hotel",
            filesystem_identifier="fs-deleted",
            quota_unit=StorageHotel.QuotaUnit.KB,
            billing_account=billing_account,
            status=StorageHotel.ResourceStatus.ACTIVE,
            deleted_at=date(2026, 1, 2),
        )
        StorageHotelDailyQuota.objects.create(
            storage_hotel=sh, date=date(2026, 1, 1), quota_raw=10_000_000_000,
        )
        StorageHotelDailyQuota.objects.create(
            storage_hotel=sh, date=date(2026, 1, 2), quota_raw=10_000_000_000,
        )
        invoice = generate_invoice(
            billing_account_id=billing_account.pk,
            period_start=date(2026, 1, 1),
            period_end=date(2026, 1, 2),
        )
        costs = InvoiceDailyCost.objects.filter(invoice=invoice)
        assert costs.count() == 1
        assert costs.first().date == date(2026, 1, 1)

    def test_only_active_resources_billed(self, billing_account, standard_price):
        StorageHotel.objects.create(
            name="retired-hotel",
            filesystem_identifier="fs-retired",
            billing_account=billing_account,
            status=StorageHotel.ResourceStatus.RETIRED,
        )
        active = StorageHotel.objects.create(
            name="active-hotel",
            filesystem_identifier="fs-active",
            billing_account=billing_account,
            status=StorageHotel.ResourceStatus.ACTIVE,
        )
        StorageHotelDailyQuota.objects.create(
            storage_hotel=active, date=date(2026, 1, 1), quota_raw=10_000_000_000,
        )
        invoice = generate_invoice(
            billing_account_id=billing_account.pk,
            period_start=date(2026, 1, 1),
            period_end=date(2026, 1, 1),
        )
        lines = InvoiceLine.objects.filter(invoice=invoice)
        assert lines.count() == 1
        assert lines.first().resource_id == active.pk

    def test_no_billable_resources_fails(self, billing_account, standard_price):
        with pytest.raises(InvoiceGenerationError, match="No billable resources"):
            generate_invoice(
                billing_account_id=billing_account.pk,
                period_start=date(2026, 1, 1),
                period_end=date(2026, 1, 1),
            )
