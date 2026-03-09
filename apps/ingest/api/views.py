import django_filters
from rest_framework import status
from rest_framework.generics import ListAPIView, get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.billing.models import StorageHotel, StorageHotelDailyQuota
from apps.ingest.api.serializers import QuotaIngestionSerializer, StorageHotelDailyQuotaSerializer
from apps.ingest.services.ingest_quota import (
    DuplicateQuotaError,
    ingest_storage_hotel_quota,
)


class QuotaDailyFilter(django_filters.FilterSet):
    class Meta:
        model = StorageHotelDailyQuota
        fields = {
            "date": ["exact", "gte", "lte"],
        }


class QuotaHistoryView(ListAPIView):
    serializer_class = StorageHotelDailyQuotaSerializer
    filterset_class = QuotaDailyFilter

    def get_queryset(self):
        storage_hotel = get_object_or_404(StorageHotel, pk=self.kwargs["storage_hotel_pk"])
        return StorageHotelDailyQuota.objects.filter(storage_hotel=storage_hotel).order_by("date")


class QuotaIngestionView(APIView):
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

        return Response(
            {
                "id": daily_quota.pk,
                "storage_hotel_id": storage_hotel.pk,
                "date": str(daily_quota.date),
                "quota_raw": daily_quota.quota_raw,
            },
            status=status.HTTP_201_CREATED,
        )
