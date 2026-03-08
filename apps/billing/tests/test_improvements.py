"""
Tests for improvements 1-5:
1. Price prefetch (no per-day DB queries) — covered implicitly by existing tests passing
2. force+autofill with no prior quota skips resource instead of failing
3. Service-level validation of period_start > period_end
4. Customer-visible totals rounded to 2 decimal places
5. Invoice.total field
"""
import pytest
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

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
    generate_invoice,
)

TWO_PLACES = Decimal("0.01")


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


@pytest.fixture
def storage_hotel(db, billing_account):
    return StorageHotel.objects.create(
        name="storage-hotel-01",
        filesystem_identifier="fs-001",
        quota_unit=StorageHotel.QuotaUnit.KB,
        billing_account=billing_account,
        status=StorageHotel.ResourceStatus.ACTIVE,
    )


class TestForceAutofillNoHistory:
    """Item 2: force+autofill when a resource has no prior quota should skip it, not fail."""

    def test_force_autofill_skips_resource_with_no_history(self, billing_account, standard_price):
        # Resource with quota
        sh_with = StorageHotel.objects.create(
            name="has-quota",
            filesystem_identifier="fs-has",
            quota_unit=StorageHotel.QuotaUnit.KB,
            billing_account=billing_account,
            status=StorageHotel.ResourceStatus.ACTIVE,
        )
        StorageHotelDailyQuota.objects.create(
            storage_hotel=sh_with, date=date(2026, 1, 1), quota_raw=10_000_000_000,
        )

        # Resource with NO quota at all
        StorageHotel.objects.create(
            name="no-quota",
            filesystem_identifier="fs-none",
            quota_unit=StorageHotel.QuotaUnit.KB,
            billing_account=billing_account,
            status=StorageHotel.ResourceStatus.ACTIVE,
        )

        # force+autofill should succeed, billing only the resource with data
        invoice = generate_invoice(
            billing_account_id=billing_account.pk,
            period_start=date(2026, 1, 1),
            period_end=date(2026, 1, 1),
            force=True,
            autofill_missing_days=True,
        )
        lines = InvoiceLine.objects.filter(invoice=invoice)
        assert lines.count() == 1
        assert lines.first().resource_id == sh_with.pk
        assert invoice.metadata.get("force_used") is True

    def test_force_autofill_all_resources_no_history_still_creates_invoice(
        self, billing_account, standard_price
    ):
        StorageHotel.objects.create(
            name="no-quota",
            filesystem_identifier="fs-none",
            quota_unit=StorageHotel.QuotaUnit.KB,
            billing_account=billing_account,
            status=StorageHotel.ResourceStatus.ACTIVE,
        )
        # Should still create an invoice (empty but valid) since force=True
        invoice = generate_invoice(
            billing_account_id=billing_account.pk,
            period_start=date(2026, 1, 1),
            period_end=date(2026, 1, 1),
            force=True,
            autofill_missing_days=True,
        )
        assert invoice.pk is not None
        assert InvoiceDailyCost.objects.filter(invoice=invoice).count() == 0


class TestServiceDateRangeValidation:
    """Item 3: generate_invoice should reject period_start > period_end."""

    def test_invalid_date_range_rejected(self, billing_account, storage_hotel, standard_price):
        with pytest.raises(InvoiceGenerationError, match="period_start must be <= period_end"):
            generate_invoice(
                billing_account_id=billing_account.pk,
                period_start=date(2026, 1, 31),
                period_end=date(2026, 1, 1),
            )


class TestRounding:
    """Item 4: Customer-visible totals (InvoiceLine.total_cost_nok) rounded to 2 decimals."""

    def test_line_total_rounded_to_two_decimals(self, billing_account, storage_hotel, standard_price):
        StorageHotelDailyQuota.objects.create(
            storage_hotel=storage_hotel, date=date(2026, 1, 1), quota_raw=9_000_000_000,
        )
        invoice = generate_invoice(
            billing_account_id=billing_account.pk,
            period_start=date(2026, 1, 1),
            period_end=date(2026, 1, 1),
        )
        line = InvoiceLine.objects.get(invoice=invoice)
        # 9 * 500 / 365 = 12.32876712... -> rounded to 12.33
        assert line.total_cost_nok == Decimal("12.33")

    def test_multi_day_line_total_rounded(self, billing_account, storage_hotel, standard_price):
        """Sum daily costs at full precision, then round the total."""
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
        line = InvoiceLine.objects.get(invoice=invoice)
        # Sum at full precision then round
        day1 = Decimal("9") * Decimal("500") / Decimal("365")
        day2 = Decimal("10") * Decimal("400") / Decimal("365")
        day3 = Decimal("10") * Decimal("400") / Decimal("365")
        expected = (day1 + day2 + day3).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
        assert line.total_cost_nok == expected

    def test_daily_costs_keep_full_precision(self, billing_account, storage_hotel, standard_price):
        """Daily cost rows should NOT be rounded to 2 decimals."""
        StorageHotelDailyQuota.objects.create(
            storage_hotel=storage_hotel, date=date(2026, 1, 1), quota_raw=9_000_000_000,
        )
        invoice = generate_invoice(
            billing_account_id=billing_account.pk,
            period_start=date(2026, 1, 1),
            period_end=date(2026, 1, 1),
        )
        daily = InvoiceDailyCost.objects.get(invoice=invoice)
        # Should have more than 2 decimal places of precision
        assert daily.daily_cost_nok != daily.daily_cost_nok.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


class TestInvoiceTotal:
    """Item 5: Invoice.total field — rounded to 2 decimals, sum of all lines."""

    def test_invoice_has_total(self, billing_account, storage_hotel, standard_price):
        StorageHotelDailyQuota.objects.create(
            storage_hotel=storage_hotel, date=date(2026, 1, 1), quota_raw=10_000_000_000,
        )
        invoice = generate_invoice(
            billing_account_id=billing_account.pk,
            period_start=date(2026, 1, 1),
            period_end=date(2026, 1, 1),
        )
        invoice.refresh_from_db()
        # 10 * 400 / 365 = 10.95890... -> 10.96
        expected = (Decimal("10") * Decimal("400") / Decimal("365")).quantize(
            TWO_PLACES, rounding=ROUND_HALF_UP
        )
        assert invoice.total == expected

    def test_invoice_total_matches_sum_of_lines(self, billing_account, standard_price):
        sh1 = StorageHotel.objects.create(
            name="hotel-1", filesystem_identifier="fs-1",
            quota_unit=StorageHotel.QuotaUnit.KB,
            billing_account=billing_account,
            status=StorageHotel.ResourceStatus.ACTIVE,
        )
        sh2 = StorageHotel.objects.create(
            name="hotel-2", filesystem_identifier="fs-2",
            quota_unit=StorageHotel.QuotaUnit.KB,
            billing_account=billing_account,
            status=StorageHotel.ResourceStatus.ACTIVE,
        )
        StorageHotelDailyQuota.objects.create(
            storage_hotel=sh1, date=date(2026, 1, 1), quota_raw=9_000_000_000,
        )
        StorageHotelDailyQuota.objects.create(
            storage_hotel=sh2, date=date(2026, 1, 1), quota_raw=10_000_000_000,
        )
        invoice = generate_invoice(
            billing_account_id=billing_account.pk,
            period_start=date(2026, 1, 1),
            period_end=date(2026, 1, 1),
        )
        invoice.refresh_from_db()
        lines = InvoiceLine.objects.filter(invoice=invoice)
        assert invoice.total == sum(l.total_cost_nok for l in lines)

    def test_invoice_total_in_api_response(self, billing_account, storage_hotel, standard_price):
        from django.urls import reverse
        from rest_framework.test import APIClient

        StorageHotelDailyQuota.objects.create(
            storage_hotel=storage_hotel, date=date(2026, 1, 1), quota_raw=10_000_000_000,
        )
        client = APIClient()
        gen_resp = client.post(
            reverse("invoice-generate"),
            {
                "billing_account_id": billing_account.pk,
                "period_start": "2026-01-01",
                "period_end": "2026-01-01",
            },
            format="json",
        )
        assert gen_resp.status_code == 201
        assert "total" in gen_resp.data
        assert gen_resp.data["total"] is not None
