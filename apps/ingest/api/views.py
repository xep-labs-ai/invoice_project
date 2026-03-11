from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.generics import ListAPIView, get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.billing.models import StorageHotel, StorageHotelDailyQuota
from apps.ingest.api.filters import QuotaDailyFilter
from apps.ingest.api.serializers import QuotaIngestionSerializer, StorageHotelDailyQuotaSerializer
from apps.ingest.services.ingest_quota import (
    DuplicateQuotaError,
    ingest_storage_hotel_quota,
)


class QuotaHistoryView(ListAPIView):
    serializer_class = StorageHotelDailyQuotaSerializer
    filterset_class = QuotaDailyFilter

    def get_queryset(self):
        storage_hotel = get_object_or_404(StorageHotel, pk=self.kwargs["storage_hotel_pk"])
        return StorageHotelDailyQuota.objects.filter(storage_hotel=storage_hotel).order_by("date")


class QuotaIngestionView(APIView):
    @extend_schema(
        request=QuotaIngestionSerializer,
        responses={
            201: StorageHotelDailyQuotaSerializer,
            409: OpenApiResponse(description="Duplicate quota snapshot for this storage hotel and date"),
        },
    )
    def post(self, request, storage_hotel_pk):
        storage_hotel = get_object_or_404(StorageHotel, pk=storage_hotel_pk)
        serializer = QuotaIngestionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            daily_quota = ingest_storage_hotel_quota(
                storage_hotel=storage_hotel,
                date=serializer.validated_data["date"],
                quota_raw=serializer.validated_data["quota_raw"],
                raw_payload=request.data,
                request_id=request.META.get("HTTP_X_REQUEST_ID", ""),
            )
        except DuplicateQuotaError:
            return Response(
                {
                    "code": "duplicate_quota_snapshot",
                    "message": "A quota snapshot already exists for this storage hotel and date.",
                },
                status=status.HTTP_409_CONFLICT,
            )

        response_serializer = StorageHotelDailyQuotaSerializer(daily_quota)
        return Response(response_serializer.data, status=status.HTTP_201_CREATED)
