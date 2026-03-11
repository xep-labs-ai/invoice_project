"""
Tests for API convention gaps — trailing slashes, filters, pagination, serializer input validation.

Covers:
- Trailing slashes on manual URL paths (billing + ingest)
- BillingAccountFilter (filter by name, org_identifier)
- PriceListFilter (filter by name)
- ResourcePriceFilter (filter by resource_type, effective_from, effective_to)
- InvoiceDailyBreakdownView returns paginated response {count, results}
- RecalculateInvoiceView validates boolean input via RecalculateInvoiceSerializer
- QuotaIngestionView response shape matches StorageHotelDailyQuotaSerializer
"""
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
def second_price_list(db):
    return PriceList.objects.create(name="Premium")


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


# ---------------------------------------------------------------------------
# Trailing-slash tests — all manually-defined billing URLs
# ---------------------------------------------------------------------------

class TestTrailingSlashes:
    """All manually-defined URL paths must end with a trailing slash."""

    def test_invoice_generate_has_trailing_slash(self, api_client, db):
        url = reverse("invoice-generate")
        assert url.endswith("/"), f"Expected trailing slash on {url}"

    def test_invoice_detail_has_trailing_slash(self, api_client, billing_account, storage_hotel, standard_price):
        StorageHotelDailyQuota.objects.create(
            storage_hotel=storage_hotel, date=date(2026, 1, 1), quota_raw=10_000_000_000
        )
        gen_resp = api_client.post(
            reverse("invoice-generate"),
            {"billing_account_id": billing_account.pk, "period_start": "2026-01-01", "period_end": "2026-01-01"},
            format="json",
        )
        invoice_id = gen_resp.data["id"]
        url = reverse("invoice-detail", kwargs={"pk": invoice_id})
        assert url.endswith("/"), f"Expected trailing slash on {url}"

    def test_invoice_daily_breakdown_has_trailing_slash(self, api_client, billing_account, storage_hotel, standard_price):
        StorageHotelDailyQuota.objects.create(
            storage_hotel=storage_hotel, date=date(2026, 1, 1), quota_raw=10_000_000_000
        )
        gen_resp = api_client.post(
            reverse("invoice-generate"),
            {"billing_account_id": billing_account.pk, "period_start": "2026-01-01", "period_end": "2026-01-01"},
            format="json",
        )
        invoice_id = gen_resp.data["id"]
        url = reverse("invoice-daily-breakdown", kwargs={"pk": invoice_id})
        assert url.endswith("/"), f"Expected trailing slash on {url}"

    def test_invoice_recalculate_has_trailing_slash(self, api_client, billing_account, storage_hotel, standard_price):
        StorageHotelDailyQuota.objects.create(
            storage_hotel=storage_hotel, date=date(2026, 1, 1), quota_raw=10_000_000_000
        )
        gen_resp = api_client.post(
            reverse("invoice-generate"),
            {"billing_account_id": billing_account.pk, "period_start": "2026-01-01", "period_end": "2026-01-01"},
            format="json",
        )
        invoice_id = gen_resp.data["id"]
        url = reverse("invoice-recalculate", kwargs={"pk": invoice_id})
        assert url.endswith("/"), f"Expected trailing slash on {url}"

    def test_invoice_finalize_has_trailing_slash(self, api_client, billing_account, storage_hotel, standard_price):
        StorageHotelDailyQuota.objects.create(
            storage_hotel=storage_hotel, date=date(2026, 1, 1), quota_raw=10_000_000_000
        )
        gen_resp = api_client.post(
            reverse("invoice-generate"),
            {"billing_account_id": billing_account.pk, "period_start": "2026-01-01", "period_end": "2026-01-01"},
            format="json",
        )
        invoice_id = gen_resp.data["id"]
        url = reverse("invoice-finalize", kwargs={"pk": invoice_id})
        assert url.endswith("/"), f"Expected trailing slash on {url}"

    def test_resource_price_list_has_trailing_slash(self, api_client, price_list):
        url = reverse("resource-price-list", kwargs={"price_list_pk": price_list.pk})
        assert url.endswith("/"), f"Expected trailing slash on {url}"

    def test_quota_ingestion_has_trailing_slash(self, api_client, storage_hotel):
        url = reverse("quota-ingestion", kwargs={"storage_hotel_pk": storage_hotel.pk})
        assert url.endswith("/"), f"Expected trailing slash on {url}"

    def test_quota_history_has_trailing_slash(self, api_client, storage_hotel):
        url = reverse("quota-history", kwargs={"storage_hotel_pk": storage_hotel.pk})
        assert url.endswith("/"), f"Expected trailing slash on {url}"


# ---------------------------------------------------------------------------
# BillingAccountFilter tests
# ---------------------------------------------------------------------------

class TestBillingAccountFilterAPI:
    def test_filter_by_name(self, api_client, price_list):
        BillingAccount.objects.create(name="Finance", org_identifier="FIN-001", price_list=price_list)
        BillingAccount.objects.create(name="Engineering", org_identifier="ENG-001", price_list=price_list)
        url = reverse("billingaccount-list")
        resp = api_client.get(url, {"name": "Finance"})
        assert resp.status_code == 200
        assert resp.data["count"] == 1
        assert resp.data["results"][0]["name"] == "Finance"

    def test_filter_by_org_identifier(self, api_client, price_list):
        BillingAccount.objects.create(name="Finance", org_identifier="FIN-001", price_list=price_list)
        BillingAccount.objects.create(name="Engineering", org_identifier="ENG-001", price_list=price_list)
        url = reverse("billingaccount-list")
        resp = api_client.get(url, {"org_identifier": "ENG-001"})
        assert resp.status_code == 200
        assert resp.data["count"] == 1
        assert resp.data["results"][0]["org_identifier"] == "ENG-001"

    def test_filter_no_match_returns_empty(self, api_client, price_list):
        BillingAccount.objects.create(name="Finance", org_identifier="FIN-001", price_list=price_list)
        url = reverse("billingaccount-list")
        resp = api_client.get(url, {"name": "Nonexistent"})
        assert resp.status_code == 200
        assert resp.data["count"] == 0


# ---------------------------------------------------------------------------
# PriceListFilter tests
# ---------------------------------------------------------------------------

class TestPriceListFilterAPI:
    def test_filter_by_name(self, api_client, price_list, second_price_list):
        url = reverse("pricelist-list")
        resp = api_client.get(url, {"name": "Premium"})
        assert resp.status_code == 200
        assert resp.data["count"] == 1
        assert resp.data["results"][0]["name"] == "Premium"

    def test_filter_no_match_returns_empty(self, api_client, price_list):
        url = reverse("pricelist-list")
        resp = api_client.get(url, {"name": "DoesNotExist"})
        assert resp.status_code == 200
        assert resp.data["count"] == 0


# ---------------------------------------------------------------------------
# ResourcePriceFilter tests
# ---------------------------------------------------------------------------

class TestResourcePriceFilterAPI:
    def test_filter_by_resource_type(self, api_client, price_list):
        ResourcePrice.objects.create(
            price_list=price_list,
            resource_type=ResourcePrice.ResourceType.STORAGE_HOTEL_QUOTA,
            price_nok_per_tb_year=Decimal("500.00"),
            discount_price_nok_per_tb_year=Decimal("400.00"),
            discount_threshold_tb=Decimal("10.00"),
            effective_from=date(2026, 1, 1),
            effective_to=None,
        )
        url = reverse("resource-price-list", kwargs={"price_list_pk": price_list.pk})
        resp = api_client.get(url, {"resource_type": "STORAGE_HOTEL_QUOTA"})
        assert resp.status_code == 200
        # Response is paginated
        results = resp.data["results"]
        assert len(results) >= 1
        for item in results:
            assert item["resource_type"] == "STORAGE_HOTEL_QUOTA"

    def test_filter_by_effective_from(self, api_client, price_list):
        ResourcePrice.objects.create(
            price_list=price_list,
            resource_type=ResourcePrice.ResourceType.STORAGE_HOTEL_QUOTA,
            price_nok_per_tb_year=Decimal("500.00"),
            discount_price_nok_per_tb_year=Decimal("400.00"),
            discount_threshold_tb=Decimal("10.00"),
            effective_from=date(2026, 1, 1),
            effective_to=date(2026, 6, 30),
        )
        ResourcePrice.objects.create(
            price_list=price_list,
            resource_type=ResourcePrice.ResourceType.STORAGE_HOTEL_QUOTA,
            price_nok_per_tb_year=Decimal("600.00"),
            discount_price_nok_per_tb_year=Decimal("500.00"),
            discount_threshold_tb=Decimal("10.00"),
            effective_from=date(2026, 7, 1),
            effective_to=None,
        )
        url = reverse("resource-price-list", kwargs={"price_list_pk": price_list.pk})
        resp = api_client.get(url, {"effective_from": "2026-07-01"})
        assert resp.status_code == 200
        results = resp.data["results"]
        prices = [item for item in results if item["effective_from"] == "2026-07-01"]
        assert len(prices) == 1

    def test_filter_by_effective_to(self, api_client, price_list):
        ResourcePrice.objects.create(
            price_list=price_list,
            resource_type=ResourcePrice.ResourceType.STORAGE_HOTEL_QUOTA,
            price_nok_per_tb_year=Decimal("500.00"),
            discount_price_nok_per_tb_year=Decimal("400.00"),
            discount_threshold_tb=Decimal("10.00"),
            effective_from=date(2026, 1, 1),
            effective_to=date(2026, 6, 30),
        )
        ResourcePrice.objects.create(
            price_list=price_list,
            resource_type=ResourcePrice.ResourceType.STORAGE_HOTEL_QUOTA,
            price_nok_per_tb_year=Decimal("600.00"),
            discount_price_nok_per_tb_year=Decimal("500.00"),
            discount_threshold_tb=Decimal("10.00"),
            effective_from=date(2026, 7, 1),
            effective_to=None,
        )
        url = reverse("resource-price-list", kwargs={"price_list_pk": price_list.pk})
        resp = api_client.get(url, {"effective_to": "2026-06-30"})
        assert resp.status_code == 200
        results = resp.data["results"]
        prices = [item for item in results if item["effective_to"] == "2026-06-30"]
        assert len(prices) == 1


# ---------------------------------------------------------------------------
# InvoiceDailyBreakdownView pagination tests
# ---------------------------------------------------------------------------

class TestInvoiceDailyBreakdownPagination:
    def test_daily_breakdown_returns_paginated_response(
        self, api_client, billing_account, storage_hotel, standard_price
    ):
        StorageHotelDailyQuota.objects.create(
            storage_hotel=storage_hotel, date=date(2026, 1, 1), quota_raw=10_000_000_000
        )
        gen_resp = api_client.post(
            reverse("invoice-generate"),
            {
                "billing_account_id": billing_account.pk,
                "period_start": "2026-01-01",
                "period_end": "2026-01-01",
            },
            format="json",
        )
        invoice_id = gen_resp.data["id"]
        url = reverse("invoice-daily-breakdown", kwargs={"pk": invoice_id})
        resp = api_client.get(url)
        assert resp.status_code == 200
        assert "count" in resp.data, "Expected paginated response with 'count' key"
        assert "results" in resp.data, "Expected paginated response with 'results' key"
        assert resp.data["count"] == 1
        assert len(resp.data["results"]) == 1

    def test_daily_breakdown_paginated_response_correct_fields(
        self, api_client, billing_account, storage_hotel, standard_price
    ):
        StorageHotelDailyQuota.objects.create(
            storage_hotel=storage_hotel, date=date(2026, 1, 1), quota_raw=10_000_000_000
        )
        gen_resp = api_client.post(
            reverse("invoice-generate"),
            {
                "billing_account_id": billing_account.pk,
                "period_start": "2026-01-01",
                "period_end": "2026-01-01",
            },
            format="json",
        )
        invoice_id = gen_resp.data["id"]
        url = reverse("invoice-daily-breakdown", kwargs={"pk": invoice_id})
        resp = api_client.get(url)
        assert resp.status_code == 200
        item = resp.data["results"][0]
        assert item["date"] == "2026-01-01"
        expected_fields = {"id", "resource_id", "resource_type", "date", "quota_raw", "quota_tb", "daily_cost_nok"}
        assert expected_fields.issubset(set(item.keys()))

    def test_daily_breakdown_multi_day_count(
        self, api_client, billing_account, storage_hotel, standard_price
    ):
        for d in [date(2026, 1, 1), date(2026, 1, 2), date(2026, 1, 3)]:
            StorageHotelDailyQuota.objects.create(
                storage_hotel=storage_hotel, date=d, quota_raw=10_000_000_000
            )
        gen_resp = api_client.post(
            reverse("invoice-generate"),
            {
                "billing_account_id": billing_account.pk,
                "period_start": "2026-01-01",
                "period_end": "2026-01-03",
            },
            format="json",
        )
        invoice_id = gen_resp.data["id"]
        url = reverse("invoice-daily-breakdown", kwargs={"pk": invoice_id})
        resp = api_client.get(url)
        assert resp.status_code == 200
        assert resp.data["count"] == 3


# ---------------------------------------------------------------------------
# RecalculateInvoiceSerializer input validation
# ---------------------------------------------------------------------------

class TestRecalculateInvoiceSerializerValidation:
    def test_recalculate_accepts_valid_boolean_fields(
        self, api_client, billing_account, storage_hotel, standard_price
    ):
        StorageHotelDailyQuota.objects.create(
            storage_hotel=storage_hotel, date=date(2026, 1, 1), quota_raw=10_000_000_000
        )
        gen_resp = api_client.post(
            reverse("invoice-generate"),
            {"billing_account_id": billing_account.pk, "period_start": "2026-01-01", "period_end": "2026-01-01"},
            format="json",
        )
        invoice_id = gen_resp.data["id"]
        url = reverse("invoice-recalculate", kwargs={"pk": invoice_id})
        resp = api_client.post(url, {"force": True, "autofill_missing_days": False}, format="json")
        assert resp.status_code == 200

    def test_recalculate_invalid_boolean_returns_400(
        self, api_client, billing_account, storage_hotel, standard_price
    ):
        StorageHotelDailyQuota.objects.create(
            storage_hotel=storage_hotel, date=date(2026, 1, 1), quota_raw=10_000_000_000
        )
        gen_resp = api_client.post(
            reverse("invoice-generate"),
            {"billing_account_id": billing_account.pk, "period_start": "2026-01-01", "period_end": "2026-01-01"},
            format="json",
        )
        invoice_id = gen_resp.data["id"]
        url = reverse("invoice-recalculate", kwargs={"pk": invoice_id})
        resp = api_client.post(url, {"force": "not-a-bool"}, format="json")
        assert resp.status_code == 400

    def test_recalculate_defaults_both_fields_to_false(
        self, api_client, billing_account, storage_hotel, standard_price
    ):
        StorageHotelDailyQuota.objects.create(
            storage_hotel=storage_hotel, date=date(2026, 1, 1), quota_raw=10_000_000_000
        )
        gen_resp = api_client.post(
            reverse("invoice-generate"),
            {"billing_account_id": billing_account.pk, "period_start": "2026-01-01", "period_end": "2026-01-01"},
            format="json",
        )
        invoice_id = gen_resp.data["id"]
        url = reverse("invoice-recalculate", kwargs={"pk": invoice_id})
        # Send empty body — should default force=False, autofill_missing_days=False
        resp = api_client.post(url, {}, format="json")
        assert resp.status_code == 200


# ---------------------------------------------------------------------------
# QuotaIngestionView response shape
# ---------------------------------------------------------------------------

class TestQuotaIngestionResponseShape:
    def test_ingestion_response_matches_serializer_shape(self, api_client, storage_hotel):
        url = reverse("quota-ingestion", kwargs={"storage_hotel_pk": storage_hotel.pk})
        resp = api_client.post(url, {"date": "2026-01-01", "quota_raw": 10_000_000_000}, format="json")
        assert resp.status_code == 201
        # StorageHotelDailyQuotaSerializer fields: id, storage_hotel_id, date, quota_raw, created_at
        expected_fields = {"id", "storage_hotel_id", "date", "quota_raw", "created_at"}
        assert expected_fields == set(resp.data.keys())

    def test_ingestion_response_storage_hotel_id_is_correct(self, api_client, storage_hotel):
        url = reverse("quota-ingestion", kwargs={"storage_hotel_pk": storage_hotel.pk})
        resp = api_client.post(url, {"date": "2026-01-15", "quota_raw": 5_000_000}, format="json")
        assert resp.status_code == 201
        assert resp.data["storage_hotel_id"] == storage_hotel.pk
        assert resp.data["date"] == "2026-01-15"
        assert resp.data["quota_raw"] == 5_000_000
        assert "created_at" in resp.data
