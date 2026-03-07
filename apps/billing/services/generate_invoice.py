import logging
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal

from django.db import transaction

from apps.billing.models import (
    BillingAccount,
    Invoice,
    InvoiceDailyCost,
    InvoiceLine,
    ResourcePrice,
    StorageHotel,
    StorageHotelDailyQuota,
)
from apps.billing.utils import convert_to_tb, days_in_year

logger = logging.getLogger(__name__)


class InvoiceGenerationError(Exception):
    pass


class MissingQuotaDaysError(InvoiceGenerationError):
    def __init__(self, missing_by_resource):
        self.missing_by_resource = missing_by_resource
        super().__init__(f"Missing quota days for {len(missing_by_resource)} resource(s)")


class MissingPriceError(InvoiceGenerationError):
    pass


def _date_range(start: date, end: date):
    current = start
    while current <= end:
        yield current
        current += timedelta(days=1)


def _get_billable_resources(billing_account: BillingAccount):
    return StorageHotel.objects.filter(
        billing_account=billing_account,
        status=StorageHotel.ResourceStatus.ACTIVE,
    )


def _is_billable_on_day(resource: StorageHotel, day: date) -> bool:
    if resource.deleted_at is not None and day >= resource.deleted_at:
        return False
    return True


def _resolve_price(price_list_id: int, resource_type: str, day: date) -> ResourcePrice:
    try:
        return ResourcePrice.objects.get(
            price_list_id=price_list_id,
            resource_type=resource_type,
            effective_from__lte=day,
            effective_to__gte=day,
        )
    except ResourcePrice.DoesNotExist:
        # Try open-ended price
        try:
            return ResourcePrice.objects.get(
                price_list_id=price_list_id,
                resource_type=resource_type,
                effective_from__lte=day,
                effective_to__isnull=True,
            )
        except ResourcePrice.DoesNotExist:
            raise MissingPriceError(
                f"No price found for {resource_type} on {day} in price_list {price_list_id}"
            )
        except ResourcePrice.MultipleObjectsReturned:
            raise MissingPriceError(
                f"Multiple open-ended prices for {resource_type} on {day} in price_list {price_list_id}"
            )
    except ResourcePrice.MultipleObjectsReturned:
        raise MissingPriceError(
            f"Overlapping prices for {resource_type} on {day} in price_list {price_list_id}"
        )


def _build_quota_map(resources, period_start, period_end):
    resource_ids = [r.pk for r in resources]
    quotas = StorageHotelDailyQuota.objects.filter(
        storage_hotel_id__in=resource_ids,
        date__gte=period_start,
        date__lte=period_end,
    ).values_list("storage_hotel_id", "date", "quota_raw")

    quota_map = {}
    for hotel_id, day, raw in quotas:
        quota_map[(hotel_id, day)] = raw
    return quota_map


def _build_autofill_lookback(resources, period_start):
    """For each resource, find the most recent quota before period_start."""
    lookback = {}
    for resource in resources:
        last_quota = (
            StorageHotelDailyQuota.objects.filter(
                storage_hotel=resource,
                date__lt=period_start,
            )
            .order_by("-date")
            .values_list("quota_raw", flat=True)
            .first()
        )
        if last_quota is not None:
            lookback[resource.pk] = last_quota
    return lookback


def generate_invoice(
    *,
    billing_account_id: int,
    period_start: date,
    period_end: date,
    force: bool = False,
    autofill_missing_days: bool = False,
) -> Invoice:
    billing_account = BillingAccount.objects.select_related("price_list").get(pk=billing_account_id)
    resources = list(_get_billable_resources(billing_account))

    if not resources:
        raise InvoiceGenerationError("No billable resources found for this billing account.")

    quota_map = _build_quota_map(resources, period_start, period_end)

    autofill_lookback = {}
    if autofill_missing_days:
        autofill_lookback = _build_autofill_lookback(resources, period_start)

    # Identify missing days and resolve quotas
    missing_by_resource = defaultdict(list)
    resolved_quotas = {}  # (resource_id, day) -> quota_raw
    metadata = {}

    for resource in resources:
        last_known_quota = autofill_lookback.get(resource.pk)
        for day in _date_range(period_start, period_end):
            if not _is_billable_on_day(resource, day):
                continue

            key = (resource.pk, day)
            if key in quota_map:
                resolved_quotas[key] = quota_map[key]
                last_known_quota = quota_map[key]
            elif autofill_missing_days and last_known_quota is not None:
                resolved_quotas[key] = last_known_quota
            elif force:
                # Skip this day — don't fail
                missing_by_resource[resource.pk].append(str(day))
            else:
                missing_by_resource[resource.pk].append(str(day))

    # Check for fatal missing days
    if missing_by_resource and not force:
        raise MissingQuotaDaysError(dict(missing_by_resource))

    if missing_by_resource:
        metadata["force_used"] = True
        metadata["missing_days"] = {str(k): v for k, v in missing_by_resource.items()}

    if autofill_missing_days:
        metadata["autofill_used"] = True

    # Price cache: (price_list_id, resource_type, day) -> ResourcePrice
    price_cache = {}

    # Compute daily costs
    daily_rows = []
    resource_type = ResourcePrice.ResourceType.STORAGE_HOTEL_QUOTA

    for resource in resources:
        for day in _date_range(period_start, period_end):
            if not _is_billable_on_day(resource, day):
                continue

            key = (resource.pk, day)
            if key not in resolved_quotas:
                continue

            quota_raw = resolved_quotas[key]
            quota_tb = convert_to_tb(quota_raw, resource.quota_unit)

            # Resolve price (with caching)
            price_key = (billing_account.price_list_id, resource_type, day)
            if price_key not in price_cache:
                price_cache[price_key] = _resolve_price(
                    billing_account.price_list_id, resource_type, day
                )
            price = price_cache[price_key]

            # Discount evaluation
            discount_applied = quota_tb >= price.discount_threshold_tb
            price_used = price.discount_price_nok_per_tb_year if discount_applied else price.price_nok_per_tb_year

            # Daily cost
            daily_cost = quota_tb * price_used / Decimal(str(days_in_year(day)))

            daily_rows.append({
                "resource_id": resource.pk,
                "resource_type": resource_type,
                "date": day,
                "quota_raw": quota_raw,
                "quota_tb": quota_tb,
                "discount_applied": discount_applied,
                "price_used_nok_per_tb_year": price_used,
                "daily_cost_nok": daily_cost,
            })

    with transaction.atomic():
        invoice = Invoice.objects.create(
            billing_account=billing_account,
            period_start=period_start,
            period_end=period_end,
            status=Invoice.InvoiceStatus.DRAFT,
            metadata=metadata,
        )

        InvoiceDailyCost.objects.bulk_create([
            InvoiceDailyCost(invoice=invoice, **row)
            for row in daily_rows
        ])

        # Aggregate into lines
        line_data = defaultdict(lambda: {"total_quota_days_tb": Decimal("0"), "total_cost_nok": Decimal("0")})
        for row in daily_rows:
            line_key = (row["resource_id"], row["resource_type"])
            line_data[line_key]["total_quota_days_tb"] += row["quota_tb"]
            line_data[line_key]["total_cost_nok"] += row["daily_cost_nok"]

        lines = []
        for (res_id, res_type), totals in line_data.items():
            lines.append(InvoiceLine(
                invoice=invoice,
                resource_type=res_type,
                resource_id=res_id,
                description=f"{res_type} resource {res_id}",
                total_quota_days_tb=totals["total_quota_days_tb"],
                total_cost_nok=totals["total_cost_nok"],
            ))
        InvoiceLine.objects.bulk_create(lines)

    logger.info(
        "Generated draft invoice %s for billing_account=%s period=%s–%s",
        invoice.pk,
        billing_account_id,
        period_start,
        period_end,
    )
    return invoice
