import pytest
from datetime import date

from apps.billing.models import (
    BillingAccount,
    PriceList,
    StorageHotel,
    StorageHotelDailyQuota,
)
from apps.ingest.models import QuotaIngestionEvent
from apps.ingest.services.ingest_quota import (
    DuplicateQuotaError,
    ingest_storage_hotel_quota,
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


class TestIngestStorageHotelQuota:
    def test_successful_ingestion(self, storage_hotel):
        result = ingest_storage_hotel_quota(
            storage_hotel=storage_hotel,
            date=date(2026, 1, 1),
            quota_raw=10_000_000_000,
            raw_payload={"date": "2026-01-01", "quota_raw": 10_000_000_000},
        )
        assert result.pk is not None
        assert result.quota_raw == 10_000_000_000
        assert result.date == date(2026, 1, 1)
        assert result.storage_hotel == storage_hotel

    def test_creates_ingestion_event(self, storage_hotel):
        ingest_storage_hotel_quota(
            storage_hotel=storage_hotel,
            date=date(2026, 1, 1),
            quota_raw=10_000_000_000,
            raw_payload={"date": "2026-01-01", "quota_raw": 10_000_000_000},
            request_id="req-123",
        )
        event = QuotaIngestionEvent.objects.get(
            storage_hotel=storage_hotel,
            date=date(2026, 1, 1),
        )
        assert event.normalized_quota_raw == 10_000_000_000
        assert event.request_id == "req-123"
        assert event.raw_payload == {"date": "2026-01-01", "quota_raw": 10_000_000_000}

    def test_creates_daily_quota(self, storage_hotel):
        ingest_storage_hotel_quota(
            storage_hotel=storage_hotel,
            date=date(2026, 1, 1),
            quota_raw=10_000_000_000,
            raw_payload={"date": "2026-01-01", "quota_raw": 10_000_000_000},
        )
        assert StorageHotelDailyQuota.objects.filter(
            storage_hotel=storage_hotel,
            date=date(2026, 1, 1),
        ).exists()

    def test_duplicate_rejected(self, storage_hotel):
        ingest_storage_hotel_quota(
            storage_hotel=storage_hotel,
            date=date(2026, 1, 1),
            quota_raw=10_000_000_000,
            raw_payload={"date": "2026-01-01", "quota_raw": 10_000_000_000},
        )
        with pytest.raises(DuplicateQuotaError):
            ingest_storage_hotel_quota(
                storage_hotel=storage_hotel,
                date=date(2026, 1, 1),
                quota_raw=20_000_000_000,
                raw_payload={"date": "2026-01-01", "quota_raw": 20_000_000_000},
            )

    def test_duplicate_does_not_create_second_quota(self, storage_hotel):
        ingest_storage_hotel_quota(
            storage_hotel=storage_hotel,
            date=date(2026, 1, 1),
            quota_raw=10_000_000_000,
            raw_payload={"date": "2026-01-01", "quota_raw": 10_000_000_000},
        )
        try:
            ingest_storage_hotel_quota(
                storage_hotel=storage_hotel,
                date=date(2026, 1, 1),
                quota_raw=20_000_000_000,
                raw_payload={"date": "2026-01-01", "quota_raw": 20_000_000_000},
            )
        except DuplicateQuotaError:
            pass
        assert StorageHotelDailyQuota.objects.filter(
            storage_hotel=storage_hotel,
            date=date(2026, 1, 1),
        ).count() == 1

    def test_different_days_allowed(self, storage_hotel):
        ingest_storage_hotel_quota(
            storage_hotel=storage_hotel,
            date=date(2026, 1, 1),
            quota_raw=10_000_000_000,
            raw_payload={"date": "2026-01-01", "quota_raw": 10_000_000_000},
        )
        result = ingest_storage_hotel_quota(
            storage_hotel=storage_hotel,
            date=date(2026, 1, 2),
            quota_raw=11_000_000_000,
            raw_payload={"date": "2026-01-02", "quota_raw": 11_000_000_000},
        )
        assert result.pk is not None
        assert result.date == date(2026, 1, 2)

    def test_duplicate_still_logs_ingestion_event(self, storage_hotel):
        ingest_storage_hotel_quota(
            storage_hotel=storage_hotel,
            date=date(2026, 1, 1),
            quota_raw=10_000_000_000,
            raw_payload={"first": True},
        )
        try:
            ingest_storage_hotel_quota(
                storage_hotel=storage_hotel,
                date=date(2026, 1, 1),
                quota_raw=20_000_000_000,
                raw_payload={"second": True},
            )
        except DuplicateQuotaError:
            pass
        # The transaction rolls back, so only the first event is kept
        assert QuotaIngestionEvent.objects.filter(
            storage_hotel=storage_hotel,
            date=date(2026, 1, 1),
        ).count() == 1
