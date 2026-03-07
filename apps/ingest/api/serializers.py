from rest_framework import serializers


class QuotaIngestionSerializer(serializers.Serializer):
    date = serializers.DateField()
    quota_raw = serializers.IntegerField(min_value=0)
