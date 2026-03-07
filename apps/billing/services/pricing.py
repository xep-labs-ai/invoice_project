from datetime import date
from decimal import Decimal

from django.db.models import Q

from apps.billing.models import ResourcePrice


class OverlappingPriceError(Exception):
    pass


def validate_no_overlapping_prices(
    *,
    price_list_id: int,
    resource_type: str,
    effective_from: date,
    effective_to: date | None,
    exclude_pk: int | None = None,
):
    qs = ResourcePrice.objects.filter(
        price_list_id=price_list_id,
        resource_type=resource_type,
    )
    if exclude_pk:
        qs = qs.exclude(pk=exclude_pk)

    # A new range overlaps an existing range if:
    # new_from <= existing_to (or existing_to is null)
    # AND new_to >= existing_from (or new_to is null)
    overlap_filter = Q(effective_from__lte=effective_to) if effective_to else Q()
    overlap_filter &= Q(effective_to__gte=effective_from) | Q(effective_to__isnull=True)

    if qs.filter(overlap_filter).exists():
        raise OverlappingPriceError(
            f"Overlapping price period for {resource_type} in price_list {price_list_id}"
        )
