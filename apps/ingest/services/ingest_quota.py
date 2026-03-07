import logging

from django.db import IntegrityError, transaction

from apps.billing.models import StorageHotel, StorageHotelDailyQuota
from apps.ingest.models import QuotaIngestionEvent

logger = logging.getLogger(__name__)


class DuplicateQuotaError(Exception):
    pass


def ingest_storage_hotel_quota(
    *,
    storage_hotel: StorageHotel,
    date,
    quota_raw: int,
    raw_payload: dict,
    request_id: str = "",
) -> StorageHotelDailyQuota:
    with transaction.atomic():
        QuotaIngestionEvent.objects.create(
            storage_hotel=storage_hotel,
            date=date,
            raw_payload=raw_payload,
            normalized_quota_raw=quota_raw,
            request_id=request_id,
        )

        try:
            daily_quota = StorageHotelDailyQuota.objects.create(
                storage_hotel=storage_hotel,
                date=date,
                quota_raw=quota_raw,
            )
        except IntegrityError:
            raise DuplicateQuotaError(
                f"A quota snapshot already exists for storage hotel {storage_hotel.pk} on {date}."
            )

    logger.info(
        "Ingested quota for storage_hotel=%s date=%s quota_raw=%s",
        storage_hotel.pk,
        date,
        quota_raw,
    )
    return daily_quota
