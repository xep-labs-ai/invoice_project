from django.db import models


class TimestampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class CreatedAtModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        abstract = True


class ResourceModel(TimestampedModel):
    class ResourceStatus(models.TextChoices):
        UNASSIGNED = "unassigned", "Unassigned"
        ACTIVE = "active", "Active"
        RETIRED = "retired", "Retired"

    billing_account = models.ForeignKey(
        "billing.BillingAccount",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="%(class)ss",
    )
    name = models.CharField(max_length=255)
    status = models.CharField(
        max_length=20,
        choices=ResourceStatus.choices,
        default=ResourceStatus.UNASSIGNED,
    )

    class Meta:
        abstract = True

    @property
    def is_billable(self) -> bool:
        return self.status == self.ResourceStatus.ACTIVE and self.billing_account_id is not None
