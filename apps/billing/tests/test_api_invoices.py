import pytest
from datetime import date
from decimal import Decimal

from django.urls import reverse
from rest_framework.test import APIClient

from apps.billing.models import (
    BillingAccount,
    Invoice,
    PriceList,
    ResourcePrice,
    StorageHotel,
    StorageHotelDailyQuota,
)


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
def quota_day1(storage_hotel):
    return StorageHotelDailyQuota.objects.create(
        storage_hotel=storage_hotel,
        date=date(2026, 1, 1),
        quota_raw=10_000_000_000,
    )


class TestGenerateInvoiceAPI:
    def test_generate_success(self, api_client, billing_account, storage_hotel, standard_price, quota_day1):
        url = reverse("invoice-generate")
        response = api_client.post(
            url,
            {
                "billing_account_id": billing_account.pk,
                "period_start": "2026-01-01",
                "period_end": "2026-01-01",
            },
            format="json",
        )
        assert response.status_code == 201
        assert response.data["status"] == "draft"
        assert len(response.data["lines"]) == 1

    def test_generate_missing_quota_returns_422(self, api_client, billing_account, storage_hotel, standard_price):
        url = reverse("invoice-generate")
        response = api_client.post(
            url,
            {
                "billing_account_id": billing_account.pk,
                "period_start": "2026-01-01",
                "period_end": "2026-01-01",
            },
            format="json",
        )
        assert response.status_code == 422
        assert response.data["code"] == "missing_quota_days"

    def test_generate_invalid_range_returns_400(self, api_client, billing_account):
        url = reverse("invoice-generate")
        response = api_client.post(
            url,
            {
                "billing_account_id": billing_account.pk,
                "period_start": "2026-01-31",
                "period_end": "2026-01-01",
            },
            format="json",
        )
        assert response.status_code == 400


class TestInvoiceDetailAPI:
    def test_retrieve_invoice(self, api_client, billing_account, storage_hotel, standard_price, quota_day1):
        gen_url = reverse("invoice-generate")
        gen_resp = api_client.post(
            gen_url,
            {
                "billing_account_id": billing_account.pk,
                "period_start": "2026-01-01",
                "period_end": "2026-01-01",
            },
            format="json",
        )
        invoice_id = gen_resp.data["id"]

        url = reverse("invoice-detail", kwargs={"pk": invoice_id})
        response = api_client.get(url)
        assert response.status_code == 200
        assert response.data["id"] == invoice_id

    def test_daily_breakdown(self, api_client, billing_account, storage_hotel, standard_price, quota_day1):
        gen_url = reverse("invoice-generate")
        gen_resp = api_client.post(
            gen_url,
            {
                "billing_account_id": billing_account.pk,
                "period_start": "2026-01-01",
                "period_end": "2026-01-01",
            },
            format="json",
        )
        invoice_id = gen_resp.data["id"]

        url = reverse("invoice-daily-breakdown", kwargs={"pk": invoice_id})
        response = api_client.get(url)
        assert response.status_code == 200
        assert len(response.data) == 1
        assert response.data[0]["date"] == "2026-01-01"


class TestFinalizeInvoiceAPI:
    def test_finalize_draft(self, api_client, billing_account, storage_hotel, standard_price, quota_day1):
        gen_url = reverse("invoice-generate")
        gen_resp = api_client.post(
            gen_url,
            {
                "billing_account_id": billing_account.pk,
                "period_start": "2026-01-01",
                "period_end": "2026-01-01",
            },
            format="json",
        )
        invoice_id = gen_resp.data["id"]

        url = reverse("invoice-finalize", kwargs={"pk": invoice_id})
        response = api_client.post(url, format="json")
        assert response.status_code == 200
        assert response.data["status"] == "finalized"
        assert response.data["invoice_number"] is not None

    def test_finalize_already_finalized_returns_422(self, api_client, billing_account, storage_hotel, standard_price, quota_day1):
        gen_url = reverse("invoice-generate")
        gen_resp = api_client.post(
            gen_url,
            {
                "billing_account_id": billing_account.pk,
                "period_start": "2026-01-01",
                "period_end": "2026-01-01",
            },
            format="json",
        )
        invoice_id = gen_resp.data["id"]

        finalize_url = reverse("invoice-finalize", kwargs={"pk": invoice_id})
        api_client.post(finalize_url, format="json")
        response = api_client.post(finalize_url, format="json")
        assert response.status_code == 422


class TestRecalculateInvoiceAPI:
    def test_recalculate_draft(self, api_client, billing_account, storage_hotel, standard_price, quota_day1):
        gen_url = reverse("invoice-generate")
        gen_resp = api_client.post(
            gen_url,
            {
                "billing_account_id": billing_account.pk,
                "period_start": "2026-01-01",
                "period_end": "2026-01-01",
            },
            format="json",
        )
        invoice_id = gen_resp.data["id"]

        url = reverse("invoice-recalculate", kwargs={"pk": invoice_id})
        response = api_client.post(url, format="json")
        assert response.status_code == 200
        assert response.data["status"] == "draft"

    def test_recalculate_finalized_returns_422(self, api_client, billing_account, storage_hotel, standard_price, quota_day1):
        gen_url = reverse("invoice-generate")
        gen_resp = api_client.post(
            gen_url,
            {
                "billing_account_id": billing_account.pk,
                "period_start": "2026-01-01",
                "period_end": "2026-01-01",
            },
            format="json",
        )
        invoice_id = gen_resp.data["id"]

        finalize_url = reverse("invoice-finalize", kwargs={"pk": invoice_id})
        api_client.post(finalize_url, format="json")

        url = reverse("invoice-recalculate", kwargs={"pk": invoice_id})
        response = api_client.post(url, format="json")
        assert response.status_code == 422
