from rest_framework import viewsets

from apps.billing.api.serializers import (
    BillingAccountSerializer,
    PriceListSerializer,
    ResourcePriceSerializer,
    StorageHotelSerializer,
)
from apps.billing.models import (
    BillingAccount,
    PriceList,
    ResourcePrice,
    StorageHotel,
)


class BillingAccountViewSet(viewsets.ModelViewSet):
    queryset = BillingAccount.objects.all()
    serializer_class = BillingAccountSerializer
    http_method_names = ["get", "post", "patch", "head", "options"]


class StorageHotelViewSet(viewsets.ModelViewSet):
    queryset = StorageHotel.objects.all()
    serializer_class = StorageHotelSerializer
    http_method_names = ["get", "post", "patch", "head", "options"]
    filterset_fields = ["billing_account", "status", "filesystem_identifier"]


class PriceListViewSet(viewsets.ModelViewSet):
    queryset = PriceList.objects.all()
    serializer_class = PriceListSerializer
    http_method_names = ["get", "post", "head", "options"]


class ResourcePriceViewSet(viewsets.ModelViewSet):
    serializer_class = ResourcePriceSerializer
    http_method_names = ["get", "post", "head", "options"]

    def get_queryset(self):
        return ResourcePrice.objects.filter(price_list_id=self.kwargs["price_list_pk"])

    def perform_create(self, serializer):
        serializer.save(price_list_id=self.kwargs["price_list_pk"])
