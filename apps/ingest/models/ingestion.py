from django.db import models

from apps.billing.models.base import CreatedAtModel
from apps.billing.models.storage_hotel import StorageHotel


class QuotaIngestionEvent(CreatedAtModel):
    storage_hotel = models.ForeignKey(
        StorageHotel,
        on_delete=models.PROTECT,
        related_name="ingestion_events",
    )
    date = models.DateField()
    raw_payload = models.JSONField()
    normalized_quota_raw = models.BigIntegerField()
    request_id = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        db_table = "quota_ingestion_event"
        indexes = [
            models.Index(fields=["storage_hotel", "date"], name="idx_ingest_hotel_date"),
            models.Index(fields=["request_id"], name="idx_ingest_request_id"),
        ]

    def __str__(self):
        return f"Ingestion {self.storage_hotel.name} @ {self.date}"
