from django.urls import path
from rest_framework.routers import DefaultRouter

from apps.billing.api.invoice_views import (
    FinalizeInvoiceView,
    GenerateInvoiceView,
    InvoiceDailyBreakdownView,
    InvoiceDetailView,
    InvoiceListView,
    RecalculateInvoiceView,
)
from apps.billing.api.views import (
    BillingAccountViewSet,
    PriceListViewSet,
    ResourcePriceViewSet,
    StorageHotelViewSet,
)

router = DefaultRouter()
router.register(r"billing-accounts", BillingAccountViewSet)
router.register(r"storage-hotels", StorageHotelViewSet)
router.register(r"price-lists", PriceListViewSet)

urlpatterns = router.urls + [
    path(
        "price-lists/<int:price_list_pk>/resource-prices/",
        ResourcePriceViewSet.as_view({"get": "list", "post": "create"}),
        name="resource-price-list",
    ),
    path("invoices/", InvoiceListView.as_view(), name="invoice-list"),
    path("invoices/generate/", GenerateInvoiceView.as_view(), name="invoice-generate"),
    path("invoices/<int:pk>/", InvoiceDetailView.as_view(), name="invoice-detail"),
    path("invoices/<int:pk>/daily-breakdown/", InvoiceDailyBreakdownView.as_view(), name="invoice-daily-breakdown"),
    path("invoices/<int:pk>/recalculate/", RecalculateInvoiceView.as_view(), name="invoice-recalculate"),
    path("invoices/<int:pk>/finalize/", FinalizeInvoiceView.as_view(), name="invoice-finalize"),
]
