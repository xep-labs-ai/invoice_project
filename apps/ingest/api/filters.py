"""django-filter FilterSet classes for the ingest app."""

import django_filters

from apps.billing.models import StorageHotelDailyQuota


class QuotaDailyFilter(django_filters.FilterSet):
    class Meta:
        model = StorageHotelDailyQuota
        fields = {
            "date": ["exact", "gte", "lte"],
        }
