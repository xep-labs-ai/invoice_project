from django.urls import path
from rest_framework.routers import DefaultRouter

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
        "price-lists/<int:price_list_pk>/resource-prices",
        ResourcePriceViewSet.as_view({"get": "list", "post": "create"}),
        name="resource-price-list",
    ),
]
