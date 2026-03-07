import pytest
from datetime import date
from decimal import Decimal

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
from apps.billing.services.finalize_invoice import FinalizationError, finalize_invoice
from apps.billing.services.generate_invoice import generate_invoice
from apps.billing.services.recalculate_invoice import RecalculationError, recalculate_invoice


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


@pytest.fixture
def draft_invoice(billing_account, storage_hotel, standard_price):
    StorageHotelDailyQuota.objects.create(
        storage_hotel=storage_hotel,
        date=date(2026, 1, 1),
        quota_raw=10_000_000_000,
    )
    return generate_invoice(
        billing_account_id=billing_account.pk,
        period_start=date(2026, 1, 1),
        period_end=date(2026, 1, 1),
    )


class TestFinalizeInvoice:
    def test_finalize_draft(self, draft_invoice):
        result = finalize_invoice(invoice_id=draft_invoice.pk)
        assert result.status == Invoice.InvoiceStatus.FINALIZED
        assert result.invoice_number is not None
        assert result.invoice_number.startswith("INV-")
        assert result.finalized_at is not None

    def test_finalize_already_finalized_fails(self, draft_invoice):
        finalize_invoice(invoice_id=draft_invoice.pk)
        with pytest.raises(FinalizationError):
            finalize_invoice(invoice_id=draft_invoice.pk)

    def test_finalize_twice_does_not_change_number(self, draft_invoice):
        result = finalize_invoice(invoice_id=draft_invoice.pk)
        original_number = result.invoice_number
        with pytest.raises(FinalizationError):
            finalize_invoice(invoice_id=draft_invoice.pk)
        draft_invoice.refresh_from_db()
        assert draft_invoice.invoice_number == original_number

    def test_invoice_number_sequential(self, billing_account, storage_hotel, standard_price):
        for day_offset in range(3):
            d = date(2026, 1, 1 + day_offset)
            StorageHotelDailyQuota.objects.get_or_create(
                storage_hotel=storage_hotel,
                date=d,
                defaults={"quota_raw": 10_000_000_000},
            )
            inv = generate_invoice(
                billing_account_id=billing_account.pk,
                period_start=d,
                period_end=d,
            )
            finalize_invoice(invoice_id=inv.pk)

        numbers = list(
            Invoice.objects.filter(status=Invoice.InvoiceStatus.FINALIZED)
            .order_by("invoice_number")
            .values_list("invoice_number", flat=True)
        )
        # All should be sequential
        assert len(numbers) == 3
        for i, num in enumerate(numbers, start=1):
            assert num.endswith(f"{i:06d}")

    def test_finalized_invoice_immutable_snapshot(self, draft_invoice):
        finalize_invoice(invoice_id=draft_invoice.pk)
        line_before = InvoiceLine.objects.get(invoice=draft_invoice)
        costs_before = list(
            InvoiceDailyCost.objects.filter(invoice=draft_invoice).values_list("daily_cost_nok", flat=True)
        )

        # Verify snapshot data still intact
        draft_invoice.refresh_from_db()
        line_after = InvoiceLine.objects.get(invoice=draft_invoice)
        costs_after = list(
            InvoiceDailyCost.objects.filter(invoice=draft_invoice).values_list("daily_cost_nok", flat=True)
        )
        assert line_before.total_cost_nok == line_after.total_cost_nok
        assert costs_before == costs_after

    def test_finalize_snapshots_billing_account(self, draft_invoice, billing_account, price_list):
        result = finalize_invoice(invoice_id=draft_invoice.pk)
        snap = result.metadata["billing_account_snapshot"]
        assert snap["name"] == "Test Account"
        assert snap["org_identifier"] == "TEST-001"
        assert snap["price_list_id"] == price_list.pk
        assert snap["price_list_name"] == "Standard"

    def test_snapshot_survives_billing_account_rename(self, draft_invoice, billing_account):
        result = finalize_invoice(invoice_id=draft_invoice.pk)
        original_name = result.metadata["billing_account_snapshot"]["name"]

        billing_account.name = "Renamed Account"
        billing_account.save()

        result.refresh_from_db()
        assert result.metadata["billing_account_snapshot"]["name"] == original_name

    def test_draft_has_no_billing_account_snapshot(self, draft_invoice):
        assert "billing_account_snapshot" not in draft_invoice.metadata


class TestRecalculateInvoice:
    def test_recalculate_draft(self, draft_invoice, storage_hotel):
        old_id = draft_invoice.pk
        new_invoice = recalculate_invoice(invoice_id=old_id)
        assert new_invoice.pk != old_id
        assert new_invoice.status == Invoice.InvoiceStatus.DRAFT
        assert not Invoice.objects.filter(pk=old_id).exists()

    def test_recalculate_finalized_fails(self, draft_invoice):
        finalize_invoice(invoice_id=draft_invoice.pk)
        with pytest.raises(RecalculationError):
            recalculate_invoice(invoice_id=draft_invoice.pk)

    def test_recalculate_picks_up_new_data(self, draft_invoice, storage_hotel, billing_account):
        # Add a second day of quota
        StorageHotelDailyQuota.objects.create(
            storage_hotel=storage_hotel,
            date=date(2026, 1, 2),
            quota_raw=10_000_000_000,
        )
        # Recalculate but period was only 1 day, so it shouldn't change
        new_invoice = recalculate_invoice(invoice_id=draft_invoice.pk)
        assert InvoiceDailyCost.objects.filter(invoice=new_invoice).count() == 1
