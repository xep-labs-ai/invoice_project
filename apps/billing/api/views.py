from rest_framework import status, viewsets
from rest_framework.response import Response

from apps.billing.api.filters import (
    BillingAccountFilter,
    PriceListFilter,
    ResourcePriceFilter,
    StorageHotelFilter,
)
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
from apps.billing.services.pricing import OverlappingPriceError, validate_no_overlapping_prices


class BillingAccountViewSet(viewsets.ModelViewSet):
    queryset = BillingAccount.objects.all()
    serializer_class = BillingAccountSerializer
    http_method_names = ["get", "post", "patch", "head", "options"]
    filterset_class = BillingAccountFilter


class StorageHotelViewSet(viewsets.ModelViewSet):
    queryset = StorageHotel.objects.all().order_by("id")
    serializer_class = StorageHotelSerializer
    http_method_names = ["get", "post", "patch", "head", "options"]
    filterset_class = StorageHotelFilter


class PriceListViewSet(viewsets.ModelViewSet):
    queryset = PriceList.objects.all().order_by("id")
    serializer_class = PriceListSerializer
    http_method_names = ["get", "post", "head", "options"]
    filterset_class = PriceListFilter


class ResourcePriceViewSet(viewsets.ModelViewSet):
    serializer_class = ResourcePriceSerializer
    http_method_names = ["get", "post", "head", "options"]
    filterset_class = ResourcePriceFilter

    def get_queryset(self):
        return ResourcePrice.objects.filter(price_list_id=self.kwargs["price_list_pk"]).order_by("id")

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        price_list_pk = self.kwargs["price_list_pk"]
        try:
            validate_no_overlapping_prices(
                price_list_id=price_list_pk,
                resource_type=serializer.validated_data["resource_type"],
                effective_from=serializer.validated_data["effective_from"],
                effective_to=serializer.validated_data.get("effective_to"),
            )
        except OverlappingPriceError as e:
            return Response(
                {"code": "overlapping_price", "message": str(e)},
                status=status.HTTP_409_CONFLICT,
            )

        serializer.save(price_list_id=price_list_pk)
        return Response(serializer.data, status=status.HTTP_201_CREATED)
