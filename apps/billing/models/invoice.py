from decimal import Decimal

from django.db import models

from apps.billing.models.base import CreatedAtModel, TimestampedModel


class Invoice(TimestampedModel):
    class InvoiceStatus(models.TextChoices):
        DRAFT = "draft", "Draft"
        FINALIZED = "finalized", "Finalized"

    invoice_number = models.CharField(max_length=20, null=True, blank=True, unique=True)
    billing_account = models.ForeignKey(
        "billing.BillingAccount",
        on_delete=models.PROTECT,
        related_name="invoices",
    )
    period_start = models.DateField()
    period_end = models.DateField()
    total = models.DecimalField(max_digits=20, decimal_places=2, default=Decimal("0.00"))
    currency = models.CharField(max_length=3, default="NOK")
    status = models.CharField(
        max_length=20,
        choices=InvoiceStatus.choices,
        default=InvoiceStatus.DRAFT,
    )
    finalized_at = models.DateTimeField(null=True, blank=True)
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        db_table = "invoice"
        indexes = [
            models.Index(fields=["billing_account", "period_start"], name="idx_inv_account_period"),
            models.Index(fields=["status", "created_at"], name="idx_inv_status_created"),
        ]

    def __str__(self):
        return f"Invoice {self.invoice_number or 'DRAFT'} ({self.period_start}–{self.period_end})"


class InvoiceLine(CreatedAtModel):
    invoice = models.ForeignKey(
        Invoice,
        on_delete=models.CASCADE,
        related_name="lines",
    )
    resource_type = models.CharField(max_length=50)
    resource_id = models.BigIntegerField()
    description = models.TextField(blank=True, default="")
    total_quota_days_tb = models.DecimalField(max_digits=20, decimal_places=10)
    total_cost_nok = models.DecimalField(max_digits=20, decimal_places=10)
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        db_table = "invoice_line"

    def __str__(self):
        return f"Line {self.resource_type}:{self.resource_id} = {self.total_cost_nok} NOK"


class InvoiceDailyCost(CreatedAtModel):
    invoice = models.ForeignKey(
        Invoice,
        on_delete=models.CASCADE,
        related_name="daily_costs",
    )
    resource_id = models.BigIntegerField()
    resource_type = models.CharField(max_length=50)
    date = models.DateField()
    quota_raw = models.BigIntegerField()
    quota_tb = models.DecimalField(max_digits=20, decimal_places=10)
    discount_applied = models.BooleanField(default=False)
    price_used_nok_per_tb_year = models.DecimalField(max_digits=12, decimal_places=2)
    daily_cost_nok = models.DecimalField(max_digits=20, decimal_places=10)

    class Meta:
        db_table = "invoice_daily_cost"
        constraints = [
            models.UniqueConstraint(
                fields=["invoice", "resource_id", "date"],
                name="uq_daily_cost_invoice_resource_date",
            ),
        ]

    def __str__(self):
        return f"{self.resource_type}:{self.resource_id} @ {self.date} = {self.daily_cost_nok} NOK"
