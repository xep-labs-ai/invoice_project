from django.db import models

from apps.billing.models.base import CreatedAtModel, TimestampedModel


class PriceList(TimestampedModel):
    name = models.CharField(max_length=255)

    class Meta:
        db_table = "price_list"

    def __str__(self):
        return self.name


class ResourcePrice(CreatedAtModel):
    class ResourceType(models.TextChoices):
        STORAGE_HOTEL_QUOTA = "STORAGE_HOTEL_QUOTA", "Storage Hotel Quota"

    price_list = models.ForeignKey(
        PriceList,
        on_delete=models.PROTECT,
        related_name="resource_prices",
    )
    resource_type = models.CharField(
        max_length=50,
        choices=ResourceType.choices,
    )
    price_nok_per_tb_year = models.DecimalField(max_digits=12, decimal_places=2)
    discount_price_nok_per_tb_year = models.DecimalField(max_digits=12, decimal_places=2)
    discount_threshold_tb = models.DecimalField(max_digits=12, decimal_places=2)
    effective_from = models.DateField()
    effective_to = models.DateField(null=True, blank=True)

    class Meta:
        db_table = "resource_price"
        indexes = [
            models.Index(
                fields=["price_list", "resource_type", "effective_from"],
                name="idx_rp_list_type_from",
            ),
        ]

    def __str__(self):
        return f"{self.resource_type} {self.price_nok_per_tb_year} NOK/TB/yr ({self.effective_from}–{self.effective_to})"
