import pytest
from datetime import date
from decimal import Decimal

from django.db import IntegrityError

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


class TestBillingAccount:
    def test_create(self, billing_account):
        assert billing_account.pk is not None
        assert billing_account.name == "Test Account"
        assert billing_account.org_identifier == "TEST-001"

    def test_unique_org_identifier(self, billing_account, price_list):
        with pytest.raises(IntegrityError):
            BillingAccount.objects.create(
                name="Duplicate",
                org_identifier="TEST-001",
                price_list=price_list,
            )

    def test_timestamps(self, billing_account):
        assert billing_account.created_at is not None
        assert billing_account.updated_at is not None


class TestStorageHotel:
    def test_create(self, storage_hotel):
        assert storage_hotel.pk is not None
        assert storage_hotel.filesystem_identifier == "fs-001"

    def test_unique_filesystem_identifier(self, storage_hotel, billing_account):
        with pytest.raises(IntegrityError):
            StorageHotel.objects.create(
                name="another",
                filesystem_identifier="fs-001",
                billing_account=billing_account,
                status=StorageHotel.ResourceStatus.ACTIVE,
            )

    def test_is_billable_active_with_account(self, storage_hotel):
        assert storage_hotel.is_billable is True

    def test_is_not_billable_unassigned(self, billing_account):
        sh = StorageHotel.objects.create(
            name="unassigned",
            filesystem_identifier="fs-002",
            billing_account=billing_account,
            status=StorageHotel.ResourceStatus.UNASSIGNED,
        )
        assert sh.is_billable is False

    def test_is_not_billable_retired(self, billing_account):
        sh = StorageHotel.objects.create(
            name="retired",
            filesystem_identifier="fs-003",
            billing_account=billing_account,
            status=StorageHotel.ResourceStatus.RETIRED,
        )
        assert sh.is_billable is False

    def test_is_not_billable_no_account(self, db):
        sh = StorageHotel.objects.create(
            name="orphan",
            filesystem_identifier="fs-004",
            status=StorageHotel.ResourceStatus.ACTIVE,
        )
        assert sh.is_billable is False

    def test_quota_unit_choices(self, storage_hotel):
        assert storage_hotel.quota_unit == "KB"
        storage_hotel.quota_unit = StorageHotel.QuotaUnit.KIB
        storage_hotel.save()
        storage_hotel.refresh_from_db()
        assert storage_hotel.quota_unit == "KIB"


class TestStorageHotelDailyQuota:
    def test_create(self, storage_hotel):
        quota = StorageHotelDailyQuota.objects.create(
            storage_hotel=storage_hotel,
            date=date(2026, 1, 1),
            quota_raw=10_000_000_000,
        )
        assert quota.pk is not None
        assert quota.quota_raw == 10_000_000_000

    def test_unique_hotel_date(self, storage_hotel):
        StorageHotelDailyQuota.objects.create(
            storage_hotel=storage_hotel,
            date=date(2026, 1, 1),
            quota_raw=10_000_000_000,
        )
        with pytest.raises(IntegrityError):
            StorageHotelDailyQuota.objects.create(
                storage_hotel=storage_hotel,
                date=date(2026, 1, 1),
                quota_raw=20_000_000_000,
            )


class TestPriceList:
    def test_create(self, price_list):
        assert price_list.pk is not None
        assert price_list.name == "Standard"


class TestResourcePrice:
    def test_create(self, price_list):
        rp = ResourcePrice.objects.create(
            price_list=price_list,
            resource_type=ResourcePrice.ResourceType.STORAGE_HOTEL_QUOTA,
            price_nok_per_tb_year=Decimal("500.00"),
            discount_price_nok_per_tb_year=Decimal("400.00"),
            discount_threshold_tb=Decimal("10.00"),
            effective_from=date(2026, 1, 1),
            effective_to=date(2026, 12, 31),
        )
        assert rp.pk is not None
        assert rp.price_nok_per_tb_year == Decimal("500.00")

    def test_open_ended_effective_to(self, price_list):
        rp = ResourcePrice.objects.create(
            price_list=price_list,
            resource_type=ResourcePrice.ResourceType.STORAGE_HOTEL_QUOTA,
            price_nok_per_tb_year=Decimal("600.00"),
            discount_price_nok_per_tb_year=Decimal("500.00"),
            discount_threshold_tb=Decimal("10.00"),
            effective_from=date(2026, 6, 1),
            effective_to=None,
        )
        assert rp.effective_to is None


class TestInvoice:
    def test_create_draft(self, billing_account):
        inv = Invoice.objects.create(
            billing_account=billing_account,
            period_start=date(2026, 1, 1),
            period_end=date(2026, 1, 31),
        )
        assert inv.status == Invoice.InvoiceStatus.DRAFT
        assert inv.invoice_number is None
        assert inv.finalized_at is None

    def test_invoice_number_unique(self, billing_account):
        Invoice.objects.create(
            billing_account=billing_account,
            period_start=date(2026, 1, 1),
            period_end=date(2026, 1, 31),
            invoice_number="INV-2026-000001",
            status=Invoice.InvoiceStatus.FINALIZED,
        )
        with pytest.raises(IntegrityError):
            Invoice.objects.create(
                billing_account=billing_account,
                period_start=date(2026, 2, 1),
                period_end=date(2026, 2, 28),
                invoice_number="INV-2026-000001",
                status=Invoice.InvoiceStatus.FINALIZED,
            )


class TestInvoiceLine:
    def test_create(self, billing_account):
        inv = Invoice.objects.create(
            billing_account=billing_account,
            period_start=date(2026, 1, 1),
            period_end=date(2026, 1, 31),
        )
        line = InvoiceLine.objects.create(
            invoice=inv,
            resource_type="STORAGE_HOTEL_QUOTA",
            resource_id=1,
            description="Storage Hotel fs-001",
            total_quota_days_tb=Decimal("310.0000000000"),
            total_cost_nok=Decimal("424.6575342466"),
        )
        assert line.pk is not None


class TestInvoiceDailyCost:
    def test_create(self, billing_account):
        inv = Invoice.objects.create(
            billing_account=billing_account,
            period_start=date(2026, 1, 1),
            period_end=date(2026, 1, 31),
        )
        dc = InvoiceDailyCost.objects.create(
            invoice=inv,
            resource_id=1,
            resource_type="STORAGE_HOTEL_QUOTA",
            date=date(2026, 1, 1),
            quota_raw=10_000_000_000,
            quota_tb=Decimal("10.0000000000"),
            discount_applied=True,
            price_used_nok_per_tb_year=Decimal("400.00"),
            daily_cost_nok=Decimal("10.9589041096"),
        )
        assert dc.pk is not None

    def test_unique_invoice_resource_date(self, billing_account):
        inv = Invoice.objects.create(
            billing_account=billing_account,
            period_start=date(2026, 1, 1),
            period_end=date(2026, 1, 31),
        )
        InvoiceDailyCost.objects.create(
            invoice=inv,
            resource_id=1,
            resource_type="STORAGE_HOTEL_QUOTA",
            date=date(2026, 1, 1),
            quota_raw=10_000_000_000,
            quota_tb=Decimal("10.0000000000"),
            discount_applied=False,
            price_used_nok_per_tb_year=Decimal("500.00"),
            daily_cost_nok=Decimal("13.6986301370"),
        )
        with pytest.raises(IntegrityError):
            InvoiceDailyCost.objects.create(
                invoice=inv,
                resource_id=1,
                resource_type="STORAGE_HOTEL_QUOTA",
                date=date(2026, 1, 1),
                quota_raw=10_000_000_000,
                quota_tb=Decimal("10.0000000000"),
                discount_applied=False,
                price_used_nok_per_tb_year=Decimal("500.00"),
                daily_cost_nok=Decimal("13.6986301370"),
            )
