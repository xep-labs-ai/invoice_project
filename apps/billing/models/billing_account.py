from django.db import models

from apps.billing.models.base import TimestampedModel


class BillingAccount(TimestampedModel):
    name = models.CharField(max_length=255)
    org_identifier = models.CharField(max_length=255, unique=True)
    price_list = models.ForeignKey(
        "billing.PriceList",
        on_delete=models.PROTECT,
        related_name="billing_accounts",
    )

    class Meta:
        db_table = "billing_account"
        ordering = ["id"]

    def __str__(self):
        return self.name
