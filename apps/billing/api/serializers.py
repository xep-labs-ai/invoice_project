from rest_framework import serializers

from apps.billing.models import (
    BillingAccount,
    Invoice,
    InvoiceDailyCost,
    InvoiceLine,
    PriceList,
    ResourcePrice,
    StorageHotel,
)


class PriceListSerializer(serializers.ModelSerializer):
    class Meta:
        model = PriceList
        fields = ["id", "name", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]


class BillingAccountSerializer(serializers.ModelSerializer):
    price_list_id = serializers.PrimaryKeyRelatedField(
        queryset=PriceList.objects.all(),
        source="price_list",
    )

    class Meta:
        model = BillingAccount
        fields = ["id", "name", "org_identifier", "price_list_id", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]


class StorageHotelSerializer(serializers.ModelSerializer):
    billing_account_id = serializers.PrimaryKeyRelatedField(
        queryset=BillingAccount.objects.all(),
        source="billing_account",
        allow_null=True,
        required=False,
    )

    class Meta:
        model = StorageHotel
        fields = [
            "id",
            "billing_account_id",
            "name",
            "filesystem_identifier",
            "quota_unit",
            "status",
            "deleted_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class ResourcePriceSerializer(serializers.ModelSerializer):
    class Meta:
        model = ResourcePrice
        fields = [
            "id",
            "price_list",
            "resource_type",
            "price_nok_per_tb_year",
            "discount_price_nok_per_tb_year",
            "discount_threshold_tb",
            "effective_from",
            "effective_to",
            "created_at",
        ]
        read_only_fields = ["id", "price_list", "created_at"]


class InvoiceDailyCostSerializer(serializers.ModelSerializer):
    class Meta:
        model = InvoiceDailyCost
        fields = [
            "id",
            "resource_id",
            "resource_type",
            "date",
            "quota_raw",
            "quota_tb",
            "discount_applied",
            "price_used_nok_per_tb_year",
            "daily_cost_nok",
        ]


class InvoiceLineSerializer(serializers.ModelSerializer):
    class Meta:
        model = InvoiceLine
        fields = [
            "id",
            "resource_type",
            "resource_id",
            "description",
            "total_quota_days_tb",
            "total_cost_nok",
            "metadata",
        ]


class InvoiceSerializer(serializers.ModelSerializer):
    lines = InvoiceLineSerializer(many=True, read_only=True)

    class Meta:
        model = Invoice
        fields = [
            "id",
            "invoice_number",
            "billing_account",
            "period_start",
            "period_end",
            "total",
            "currency",
            "status",
            "finalized_at",
            "metadata",
            "created_at",
            "updated_at",
            "lines",
        ]


class InvoiceListSerializer(serializers.ModelSerializer):
    total_amount_nok = serializers.DecimalField(source="total", max_digits=20, decimal_places=2)

    class Meta:
        model = Invoice
        fields = [
            "id",
            "invoice_number",
            "billing_account",
            "period_start",
            "period_end",
            "total_amount_nok",
            "currency",
            "status",
            "finalized_at",
            "created_at",
        ]


class GenerateInvoiceSerializer(serializers.Serializer):
    billing_account_id = serializers.IntegerField()
    period_start = serializers.DateField()
    period_end = serializers.DateField()
    force = serializers.BooleanField(default=False)
    autofill_missing_days = serializers.BooleanField(default=False)

    def validate(self, data):
        if data["period_start"] > data["period_end"]:
            raise serializers.ValidationError("period_start must be <= period_end")
        return data


class RecalculateInvoiceSerializer(serializers.Serializer):
    force = serializers.BooleanField(default=False)
    autofill_missing_days = serializers.BooleanField(default=False)
