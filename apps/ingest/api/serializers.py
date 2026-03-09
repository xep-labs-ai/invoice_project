from rest_framework import serializers

from apps.billing.models import StorageHotelDailyQuota


class QuotaIngestionSerializer(serializers.Serializer):
    date = serializers.DateField()
    quota_raw = serializers.IntegerField(min_value=0)


class StorageHotelDailyQuotaSerializer(serializers.ModelSerializer):
    storage_hotel_id = serializers.PrimaryKeyRelatedField(source="storage_hotel", read_only=True)

    class Meta:
        model = StorageHotelDailyQuota
        fields = ["id", "storage_hotel_id", "date", "quota_raw", "created_at"]
