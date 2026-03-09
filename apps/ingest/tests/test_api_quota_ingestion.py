import pytest
from datetime import date

from django.urls import reverse
from rest_framework.test import APIClient

from apps.billing.models import (
    BillingAccount,
    PriceList,
    StorageHotel,
    StorageHotelDailyQuota,
)
from apps.ingest.models import QuotaIngestionEvent


@pytest.fixture
def api_client():
    return APIClient()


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
def second_storage_hotel(db, billing_account):
    return StorageHotel.objects.create(
        name="storage-hotel-02",
        filesystem_identifier="fs-002",
        quota_unit=StorageHotel.QuotaUnit.KB,
        billing_account=billing_account,
        status=StorageHotel.ResourceStatus.ACTIVE,
    )


class TestQuotaHistoryAPI:
    def test_quota_history_empty(self, api_client, storage_hotel):
        url = reverse("quota-history", kwargs={"storage_hotel_pk": storage_hotel.pk})
        response = api_client.get(url)
        assert response.status_code == 200
        assert response.data["count"] == 0
        assert response.data["results"] == []

    def test_quota_history_returns_all_in_date_order(self, api_client, storage_hotel):
        StorageHotelDailyQuota.objects.create(storage_hotel=storage_hotel, date=date(2026, 1, 3), quota_raw=30_000)
        StorageHotelDailyQuota.objects.create(storage_hotel=storage_hotel, date=date(2026, 1, 1), quota_raw=10_000)
        StorageHotelDailyQuota.objects.create(storage_hotel=storage_hotel, date=date(2026, 1, 2), quota_raw=20_000)

        url = reverse("quota-history", kwargs={"storage_hotel_pk": storage_hotel.pk})
        response = api_client.get(url)
        assert response.status_code == 200
        assert response.data["count"] == 3
        dates = [r["date"] for r in response.data["results"]]
        assert dates == ["2026-01-01", "2026-01-02", "2026-01-03"]

    def test_quota_history_scoped_to_storage_hotel(self, api_client, storage_hotel, second_storage_hotel):
        StorageHotelDailyQuota.objects.create(storage_hotel=storage_hotel, date=date(2026, 1, 1), quota_raw=10_000)
        StorageHotelDailyQuota.objects.create(storage_hotel=storage_hotel, date=date(2026, 1, 2), quota_raw=20_000)
        StorageHotelDailyQuota.objects.create(storage_hotel=second_storage_hotel, date=date(2026, 1, 1), quota_raw=99_000)

        url = reverse("quota-history", kwargs={"storage_hotel_pk": storage_hotel.pk})
        response = api_client.get(url)
        assert response.status_code == 200
        assert response.data["count"] == 2
        for result in response.data["results"]:
            assert result["storage_hotel_id"] == storage_hotel.pk

    def test_quota_history_404_nonexistent_hotel(self, api_client, db):
        url = reverse("quota-history", kwargs={"storage_hotel_pk": 99999})
        response = api_client.get(url)
        assert response.status_code == 404

    def test_quota_history_contains_expected_fields(self, api_client, storage_hotel):
        StorageHotelDailyQuota.objects.create(storage_hotel=storage_hotel, date=date(2026, 1, 1), quota_raw=10_000)

        url = reverse("quota-history", kwargs={"storage_hotel_pk": storage_hotel.pk})
        response = api_client.get(url)
        assert response.status_code == 200
        result = response.data["results"][0]
        expected_fields = {"id", "storage_hotel_id", "date", "quota_raw", "created_at"}
        assert expected_fields.issubset(set(result.keys()))

    def test_filter_by_date_exact(self, api_client, storage_hotel):
        StorageHotelDailyQuota.objects.create(storage_hotel=storage_hotel, date=date(2026, 1, 1), quota_raw=10_000)
        StorageHotelDailyQuota.objects.create(storage_hotel=storage_hotel, date=date(2026, 1, 2), quota_raw=20_000)

        url = reverse("quota-history", kwargs={"storage_hotel_pk": storage_hotel.pk})
        response = api_client.get(url, {"date": "2026-01-01"})
        assert response.status_code == 200
        assert response.data["count"] == 1
        assert response.data["results"][0]["date"] == "2026-01-01"

    def test_filter_by_date_range(self, api_client, storage_hotel):
        StorageHotelDailyQuota.objects.create(storage_hotel=storage_hotel, date=date(2026, 1, 1), quota_raw=10_000)
        StorageHotelDailyQuota.objects.create(storage_hotel=storage_hotel, date=date(2026, 1, 5), quota_raw=50_000)
        StorageHotelDailyQuota.objects.create(storage_hotel=storage_hotel, date=date(2026, 1, 10), quota_raw=100_000)

        url = reverse("quota-history", kwargs={"storage_hotel_pk": storage_hotel.pk})
        response = api_client.get(url, {"date__gte": "2026-01-02", "date__lte": "2026-01-09"})
        assert response.status_code == 200
        assert response.data["count"] == 1
        assert response.data["results"][0]["date"] == "2026-01-05"


class TestQuotaIngestionAPI:
    def test_successful_ingestion(self, api_client, storage_hotel):
        url = reverse("quota-ingestion", kwargs={"storage_hotel_pk": storage_hotel.pk})
        response = api_client.post(
            url,
            {"date": "2026-01-01", "quota_raw": 10_000_000_000},
            format="json",
        )
        assert response.status_code == 201
        assert response.data["storage_hotel_id"] == storage_hotel.pk
        assert response.data["quota_raw"] == 10_000_000_000

    def test_duplicate_returns_409(self, api_client, storage_hotel):
        url = reverse("quota-ingestion", kwargs={"storage_hotel_pk": storage_hotel.pk})
        api_client.post(
            url,
            {"date": "2026-01-01", "quota_raw": 10_000_000_000},
            format="json",
        )
        response = api_client.post(
            url,
            {"date": "2026-01-01", "quota_raw": 20_000_000_000},
            format="json",
        )
        assert response.status_code == 409
        assert response.data["code"] == "duplicate_quota_snapshot"

    def test_nonexistent_storage_hotel_returns_404(self, api_client, db):
        url = reverse("quota-ingestion", kwargs={"storage_hotel_pk": 99999})
        response = api_client.post(
            url,
            {"date": "2026-01-01", "quota_raw": 10_000_000_000},
            format="json",
        )
        assert response.status_code == 404

    def test_invalid_payload_returns_400(self, api_client, storage_hotel):
        url = reverse("quota-ingestion", kwargs={"storage_hotel_pk": storage_hotel.pk})
        response = api_client.post(
            url,
            {"date": "not-a-date", "quota_raw": 10_000_000_000},
            format="json",
        )
        assert response.status_code == 400

    def test_missing_quota_raw_returns_400(self, api_client, storage_hotel):
        url = reverse("quota-ingestion", kwargs={"storage_hotel_pk": storage_hotel.pk})
        response = api_client.post(
            url,
            {"date": "2026-01-01"},
            format="json",
        )
        assert response.status_code == 400

    def test_creates_ingestion_event(self, api_client, storage_hotel):
        url = reverse("quota-ingestion", kwargs={"storage_hotel_pk": storage_hotel.pk})
        api_client.post(
            url,
            {"date": "2026-01-01", "quota_raw": 10_000_000_000},
            format="json",
        )
        assert QuotaIngestionEvent.objects.filter(
            storage_hotel=storage_hotel,
            date=date(2026, 1, 1),
        ).exists()

    def test_creates_daily_quota_row(self, api_client, storage_hotel):
        url = reverse("quota-ingestion", kwargs={"storage_hotel_pk": storage_hotel.pk})
        api_client.post(
            url,
            {"date": "2026-01-01", "quota_raw": 10_000_000_000},
            format="json",
        )
        quota = StorageHotelDailyQuota.objects.get(
            storage_hotel=storage_hotel,
            date=date(2026, 1, 1),
        )
        assert quota.quota_raw == 10_000_000_000
