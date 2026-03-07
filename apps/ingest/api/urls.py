from django.urls import path

from apps.ingest.api.views import QuotaIngestionView

urlpatterns = [
    path(
        "storage-hotels/<int:storage_hotel_pk>/quota",
        QuotaIngestionView.as_view(),
        name="quota-ingestion",
    ),
]
