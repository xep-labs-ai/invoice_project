from django.urls import path

from apps.ingest.api.views import QuotaHistoryView, QuotaIngestionView

urlpatterns = [
    path(
        "storage-hotels/<int:storage_hotel_pk>/quota/",
        QuotaIngestionView.as_view(),
        name="quota-ingestion",
    ),
    path(
        "storage-hotels/<int:storage_hotel_pk>/quota-history/",
        QuotaHistoryView.as_view(),
        name="quota-history",
    ),
]
