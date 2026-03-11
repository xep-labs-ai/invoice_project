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


@pytest.fixture
def second_billing_account(db, price_list):
    return BillingAccount.objects.create(
        name="Second Account",
        org_identifier="TEST-002",
        price_list=price_list,
    )


class TestInvoiceListAPI:
    def test_list_invoices_empty(self, api_client, db):
        url = reverse("invoice-list")
        response = api_client.get(url)
        assert response.status_code == 200
        assert response.data["count"] == 0
        assert response.data["results"] == []

    def test_list_invoices_returns_all(self, api_client, billing_account, storage_hotel, standard_price, quota_day1):
        gen_url = reverse("invoice-generate")
        api_client.post(
            gen_url,
            {
                "billing_account_id": billing_account.pk,
                "period_start": "2026-01-01",
                "period_end": "2026-01-01",
            },
            format="json",
        )
        api_client.post(
            gen_url,
            {
                "billing_account_id": billing_account.pk,
                "period_start": "2026-01-01",
                "period_end": "2026-01-01",
                "force": True,
            },
            format="json",
        )
        url = reverse("invoice-list")
        response = api_client.get(url)
        assert response.status_code == 200
        assert response.data["count"] == 2

    def test_list_invoices_no_nested_lines(self, api_client, billing_account, storage_hotel, standard_price, quota_day1):
        gen_url = reverse("invoice-generate")
        api_client.post(
            gen_url,
            {
                "billing_account_id": billing_account.pk,
                "period_start": "2026-01-01",
                "period_end": "2026-01-01",
            },
            format="json",
        )
        url = reverse("invoice-list")
        response = api_client.get(url)
        assert response.status_code == 200
        assert len(response.data["results"]) == 1
        assert "lines" not in response.data["results"][0]

    def test_list_invoices_contains_expected_fields(self, api_client, billing_account, storage_hotel, standard_price, quota_day1):
        gen_url = reverse("invoice-generate")
        api_client.post(
            gen_url,
            {
                "billing_account_id": billing_account.pk,
                "period_start": "2026-01-01",
                "period_end": "2026-01-01",
            },
            format="json",
        )
        url = reverse("invoice-list")
        response = api_client.get(url)
        result = response.data["results"][0]
        expected_fields = {"id", "invoice_number", "billing_account", "period_start", "period_end", "total_amount_nok", "currency", "status", "finalized_at", "created_at"}
        assert expected_fields.issubset(set(result.keys()))

    def test_filter_by_billing_account(self, api_client, billing_account, second_billing_account, storage_hotel, standard_price, quota_day1):
        gen_url = reverse("invoice-generate")
        api_client.post(
            gen_url,
            {
                "billing_account_id": billing_account.pk,
                "period_start": "2026-01-01",
                "period_end": "2026-01-01",
            },
            format="json",
        )
        # Create invoice for second account (no resources, so generate via direct model creation)
        Invoice.objects.create(
            billing_account=second_billing_account,
            period_start="2026-02-01",
            period_end="2026-02-28",
        )
        url = reverse("invoice-list")
        response = api_client.get(url, {"billing_account": billing_account.pk})
        assert response.status_code == 200
        assert response.data["count"] == 1
        assert response.data["results"][0]["billing_account"] == billing_account.pk

    def test_filter_by_status(self, api_client, billing_account, storage_hotel, standard_price, quota_day1):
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

        # Finalize it
        api_client.post(reverse("invoice-finalize", kwargs={"pk": invoice_id}), format="json")

        # Create a second draft invoice via direct model creation
        Invoice.objects.create(
            billing_account=billing_account,
            period_start="2026-02-01",
            period_end="2026-02-28",
        )

        url = reverse("invoice-list")
        draft_resp = api_client.get(url, {"status": "draft"})
        assert draft_resp.status_code == 200
        assert draft_resp.data["count"] == 1
        assert draft_resp.data["results"][0]["status"] == "draft"

        finalized_resp = api_client.get(url, {"status": "finalized"})
        assert finalized_resp.status_code == 200
        assert finalized_resp.data["count"] == 1
        assert finalized_resp.data["results"][0]["status"] == "finalized"

    def test_filter_by_period_start_range(self, api_client, billing_account):
        Invoice.objects.create(billing_account=billing_account, period_start="2026-01-01", period_end="2026-01-31")
        Invoice.objects.create(billing_account=billing_account, period_start="2026-02-01", period_end="2026-02-28")
        Invoice.objects.create(billing_account=billing_account, period_start="2026-03-01", period_end="2026-03-31")

        url = reverse("invoice-list")
        resp = api_client.get(url, {"period_start__gte": "2026-02-01", "period_start__lte": "2026-02-28"})
        assert resp.status_code == 200
        assert resp.data["count"] == 1
        assert resp.data["results"][0]["period_start"] == "2026-02-01"

    def test_filter_by_period_end_range(self, api_client, billing_account):
        Invoice.objects.create(billing_account=billing_account, period_start="2026-01-01", period_end="2026-01-31")
        Invoice.objects.create(billing_account=billing_account, period_start="2026-02-01", period_end="2026-02-28")
        Invoice.objects.create(billing_account=billing_account, period_start="2026-03-01", period_end="2026-03-31")

        url = reverse("invoice-list")
        resp = api_client.get(url, {"period_end__gte": "2026-02-01", "period_end__lte": "2026-02-28"})
        assert resp.status_code == 200
        assert resp.data["count"] == 1
        assert resp.data["results"][0]["period_end"] == "2026-02-28"

    def test_combined_filters(self, api_client, billing_account, second_billing_account):
        Invoice.objects.create(billing_account=billing_account, period_start="2026-01-01", period_end="2026-01-31")
        Invoice.objects.create(
            billing_account=billing_account,
            period_start="2026-02-01",
            period_end="2026-02-28",
            status=Invoice.InvoiceStatus.FINALIZED,
        )
        Invoice.objects.create(billing_account=second_billing_account, period_start="2026-01-01", period_end="2026-01-31")

        url = reverse("invoice-list")
        resp = api_client.get(url, {"billing_account": billing_account.pk, "status": "draft"})
        assert resp.status_code == 200
        assert resp.data["count"] == 1
        assert resp.data["results"][0]["billing_account"] == billing_account.pk
        assert resp.data["results"][0]["status"] == "draft"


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
        assert response.data["count"] == 1
        assert response.data["results"][0]["date"] == "2026-01-01"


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
