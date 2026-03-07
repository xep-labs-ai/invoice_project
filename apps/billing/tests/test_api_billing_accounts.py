import pytest
from decimal import Decimal
from datetime import date

from django.urls import reverse
from rest_framework.test import APIClient

from apps.billing.models import BillingAccount, PriceList, ResourcePrice


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def price_list(db):
    return PriceList.objects.create(name="Standard")


class TestBillingAccountAPI:
    def test_create(self, api_client, price_list):
        url = reverse("billingaccount-list")
        response = api_client.post(
            url,
            {"name": "Dept A", "org_identifier": "ORG-001", "price_list_id": price_list.pk},
            format="json",
        )
        assert response.status_code == 201
        assert response.data["name"] == "Dept A"

    def test_list(self, api_client, price_list):
        BillingAccount.objects.create(name="A", org_identifier="A-1", price_list=price_list)
        BillingAccount.objects.create(name="B", org_identifier="B-1", price_list=price_list)
        url = reverse("billingaccount-list")
        response = api_client.get(url)
        assert response.status_code == 200
        assert response.data["count"] == 2

    def test_retrieve(self, api_client, price_list):
        ba = BillingAccount.objects.create(name="A", org_identifier="A-1", price_list=price_list)
        url = reverse("billingaccount-detail", kwargs={"pk": ba.pk})
        response = api_client.get(url)
        assert response.status_code == 200
        assert response.data["org_identifier"] == "A-1"

    def test_patch(self, api_client, price_list):
        ba = BillingAccount.objects.create(name="A", org_identifier="A-1", price_list=price_list)
        url = reverse("billingaccount-detail", kwargs={"pk": ba.pk})
        response = api_client.patch(url, {"name": "Updated"}, format="json")
        assert response.status_code == 200
        assert response.data["name"] == "Updated"


class TestResourcePriceAPI:
    def test_create_price(self, api_client, price_list):
        url = reverse("resource-price-list", kwargs={"price_list_pk": price_list.pk})
        response = api_client.post(
            url,
            {
                "resource_type": "STORAGE_HOTEL_QUOTA",
                "price_nok_per_tb_year": "500.00",
                "discount_price_nok_per_tb_year": "400.00",
                "discount_threshold_tb": "10.00",
                "effective_from": "2026-01-01",
                "effective_to": "2026-06-30",
            },
            format="json",
        )
        assert response.status_code == 201

    def test_overlapping_price_returns_409(self, api_client, price_list):
        ResourcePrice.objects.create(
            price_list=price_list,
            resource_type=ResourcePrice.ResourceType.STORAGE_HOTEL_QUOTA,
            price_nok_per_tb_year=Decimal("500.00"),
            discount_price_nok_per_tb_year=Decimal("400.00"),
            discount_threshold_tb=Decimal("10.00"),
            effective_from=date(2026, 1, 1),
            effective_to=date(2026, 6, 30),
        )
        url = reverse("resource-price-list", kwargs={"price_list_pk": price_list.pk})
        response = api_client.post(
            url,
            {
                "resource_type": "STORAGE_HOTEL_QUOTA",
                "price_nok_per_tb_year": "600.00",
                "discount_price_nok_per_tb_year": "500.00",
                "discount_threshold_tb": "10.00",
                "effective_from": "2026-03-01",
                "effective_to": "2026-09-30",
            },
            format="json",
        )
        assert response.status_code == 409
        assert response.data["code"] == "overlapping_price"
