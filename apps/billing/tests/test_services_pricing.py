import pytest
from datetime import date
from decimal import Decimal

from apps.billing.models import PriceList, ResourcePrice
from apps.billing.services.pricing import OverlappingPriceError, validate_no_overlapping_prices


@pytest.fixture
def price_list(db):
    return PriceList.objects.create(name="Standard")


@pytest.fixture
def existing_price(price_list):
    return ResourcePrice.objects.create(
        price_list=price_list,
        resource_type=ResourcePrice.ResourceType.STORAGE_HOTEL_QUOTA,
        price_nok_per_tb_year=Decimal("500.00"),
        discount_price_nok_per_tb_year=Decimal("400.00"),
        discount_threshold_tb=Decimal("10.00"),
        effective_from=date(2026, 1, 1),
        effective_to=date(2026, 6, 30),
    )


class TestOverlappingPriceValidation:
    def test_no_overlap(self, price_list, existing_price):
        # After existing period
        validate_no_overlapping_prices(
            price_list_id=price_list.pk,
            resource_type="STORAGE_HOTEL_QUOTA",
            effective_from=date(2026, 7, 1),
            effective_to=date(2026, 12, 31),
        )

    def test_overlap_detected(self, price_list, existing_price):
        with pytest.raises(OverlappingPriceError):
            validate_no_overlapping_prices(
                price_list_id=price_list.pk,
                resource_type="STORAGE_HOTEL_QUOTA",
                effective_from=date(2026, 3, 1),
                effective_to=date(2026, 9, 30),
            )

    def test_overlap_with_open_ended_existing(self, price_list):
        ResourcePrice.objects.create(
            price_list=price_list,
            resource_type=ResourcePrice.ResourceType.STORAGE_HOTEL_QUOTA,
            price_nok_per_tb_year=Decimal("500.00"),
            discount_price_nok_per_tb_year=Decimal("400.00"),
            discount_threshold_tb=Decimal("10.00"),
            effective_from=date(2026, 1, 1),
            effective_to=None,
        )
        with pytest.raises(OverlappingPriceError):
            validate_no_overlapping_prices(
                price_list_id=price_list.pk,
                resource_type="STORAGE_HOTEL_QUOTA",
                effective_from=date(2026, 6, 1),
                effective_to=date(2026, 12, 31),
            )

    def test_overlap_new_open_ended(self, price_list, existing_price):
        with pytest.raises(OverlappingPriceError):
            validate_no_overlapping_prices(
                price_list_id=price_list.pk,
                resource_type="STORAGE_HOTEL_QUOTA",
                effective_from=date(2026, 3, 1),
                effective_to=None,
            )

    def test_different_resource_type_no_overlap(self, price_list, existing_price):
        validate_no_overlapping_prices(
            price_list_id=price_list.pk,
            resource_type="VM_CPU",
            effective_from=date(2026, 1, 1),
            effective_to=date(2026, 6, 30),
        )

    def test_adjacent_periods_no_overlap(self, price_list, existing_price):
        # Starts exactly one day after existing ends
        validate_no_overlapping_prices(
            price_list_id=price_list.pk,
            resource_type="STORAGE_HOTEL_QUOTA",
            effective_from=date(2026, 7, 1),
            effective_to=None,
        )
