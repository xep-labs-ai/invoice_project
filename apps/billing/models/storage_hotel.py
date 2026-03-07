from django.db import models

from apps.billing.models.base import CreatedAtModel, ResourceModel


class StorageHotel(ResourceModel):
    class QuotaUnit(models.TextChoices):
        KB = "KB", "KB (decimal)"
        KIB = "KIB", "KIB (binary)"

    filesystem_identifier = models.CharField(max_length=255, unique=True)
    quota_unit = models.CharField(
        max_length=3,
        choices=QuotaUnit.choices,
        default=QuotaUnit.KB,
    )
    deleted_at = models.DateField(null=True, blank=True)

    class Meta:
        db_table = "storage_hotel"
        indexes = [
            models.Index(fields=["billing_account", "status"], name="idx_sh_account_status"),
            models.Index(fields=["quota_unit"], name="idx_sh_quota_unit"),
        ]

    def __str__(self):
        return self.name


class StorageHotelDailyQuota(CreatedAtModel):
    storage_hotel = models.ForeignKey(
        StorageHotel,
        on_delete=models.PROTECT,
        related_name="daily_quotas",
    )
    date = models.DateField()
    quota_raw = models.BigIntegerField()

    class Meta:
        db_table = "storage_hotel_daily_quota"
        constraints = [
            models.UniqueConstraint(
                fields=["storage_hotel", "date"],
                name="uq_daily_quota_hotel_date",
            ),
        ]
        indexes = [
            models.Index(fields=["storage_hotel", "date"], name="idx_daily_quota_hotel_date"),
        ]

    def __str__(self):
        return f"{self.storage_hotel.name} @ {self.date}: {self.quota_raw}"
