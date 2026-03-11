"""django-filter FilterSet classes for the billing app."""

import django_filters

from apps.billing.models import BillingAccount, Invoice, PriceList, ResourcePrice, StorageHotel


class BillingAccountFilter(django_filters.FilterSet):
    class Meta:
        model = BillingAccount
        fields = {
            "name": ["exact"],
            "org_identifier": ["exact"],
        }


class StorageHotelFilter(django_filters.FilterSet):
    class Meta:
        model = StorageHotel
        fields = {
            "billing_account": ["exact"],
            "status": ["exact"],
            "filesystem_identifier": ["exact"],
        }


class PriceListFilter(django_filters.FilterSet):
    class Meta:
        model = PriceList
        fields = {
            "name": ["exact"],
        }


class ResourcePriceFilter(django_filters.FilterSet):
    class Meta:
        model = ResourcePrice
        fields = {
            "resource_type": ["exact"],
            "effective_from": ["exact"],
            "effective_to": ["exact"],
        }


class InvoiceFilter(django_filters.FilterSet):
    class Meta:
        model = Invoice
        fields = {
            "billing_account": ["exact"],
            "status": ["exact"],
            "period_start": ["exact", "gte", "lte"],
            "period_end": ["exact", "gte", "lte"],
        }
