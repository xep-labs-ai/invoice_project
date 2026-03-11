from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.generics import ListAPIView, get_object_or_404
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.billing.api.filters import InvoiceFilter
from apps.billing.api.serializers import (
    GenerateInvoiceSerializer,
    InvoiceDailyCostSerializer,
    InvoiceListSerializer,
    InvoiceSerializer,
    RecalculateInvoiceSerializer,
)
from apps.billing.models import Invoice, InvoiceDailyCost
from apps.billing.services.finalize_invoice import FinalizationError, finalize_invoice
from apps.billing.services.generate_invoice import (
    InvoiceGenerationError,
    MissingPriceError,
    MissingQuotaDaysError,
)
from apps.billing.services.generate_invoice import generate_invoice
from apps.billing.services.recalculate_invoice import RecalculationError, recalculate_invoice


class InvoiceListView(ListAPIView):
    queryset = Invoice.objects.all().order_by("-created_at")
    serializer_class = InvoiceListSerializer
    filterset_class = InvoiceFilter


class GenerateInvoiceView(APIView):
    @extend_schema(
        request=GenerateInvoiceSerializer,
        responses={
            201: InvoiceSerializer,
            422: OpenApiResponse(description="Missing quota data, missing price, or generation error"),
        },
    )
    def post(self, request):
        serializer = GenerateInvoiceSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        try:
            invoice = generate_invoice(
                billing_account_id=data["billing_account_id"],
                period_start=data["period_start"],
                period_end=data["period_end"],
                force=data.get("force", False),
                autofill_missing_days=data.get("autofill_missing_days", False),
            )
        except MissingQuotaDaysError as e:
            return Response(
                {
                    "code": "missing_quota_days",
                    "message": "Quota data is incomplete for the selected billing period.",
                    "details": {"missing_by_resource": e.missing_by_resource},
                },
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )
        except MissingPriceError as e:
            return Response(
                {
                    "code": "missing_price",
                    "message": str(e),
                },
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )
        except InvoiceGenerationError as e:
            return Response(
                {
                    "code": "invoice_generation_error",
                    "message": str(e),
                },
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )

        return Response(
            InvoiceSerializer(invoice).data,
            status=status.HTTP_201_CREATED,
        )


class InvoiceDetailView(APIView):
    @extend_schema(responses={200: InvoiceSerializer})
    def get(self, request, pk):
        invoice = get_object_or_404(Invoice.objects.prefetch_related("lines"), pk=pk)
        return Response(InvoiceSerializer(invoice).data)


class InvoiceDailyBreakdownView(ListAPIView):
    serializer_class = InvoiceDailyCostSerializer
    pagination_class = PageNumberPagination

    def get_queryset(self):
        invoice = get_object_or_404(Invoice, pk=self.kwargs["pk"])
        return InvoiceDailyCost.objects.filter(invoice=invoice).order_by("resource_id", "date")

    @extend_schema(responses={200: InvoiceDailyCostSerializer(many=True)})
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class RecalculateInvoiceView(APIView):
    @extend_schema(
        request=RecalculateInvoiceSerializer,
        responses={
            200: InvoiceSerializer,
            422: OpenApiResponse(description="Recalculation error or missing quota data"),
        },
    )
    def post(self, request, pk):
        serializer = RecalculateInvoiceSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        try:
            invoice = recalculate_invoice(
                invoice_id=pk,
                force=data.get("force", False),
                autofill_missing_days=data.get("autofill_missing_days", False),
            )
        except RecalculationError as e:
            return Response(
                {"code": "recalculation_error", "message": str(e)},
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )
        except MissingQuotaDaysError as e:
            return Response(
                {
                    "code": "missing_quota_days",
                    "message": "Quota data is incomplete for the selected billing period.",
                    "details": {"missing_by_resource": e.missing_by_resource},
                },
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )
        except InvoiceGenerationError as e:
            return Response(
                {"code": "invoice_generation_error", "message": str(e)},
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )

        return Response(InvoiceSerializer(invoice).data)


class FinalizeInvoiceView(APIView):
    @extend_schema(
        responses={
            200: InvoiceSerializer,
            422: OpenApiResponse(description="Finalization error"),
        },
    )
    def post(self, request, pk):
        try:
            invoice = finalize_invoice(invoice_id=pk)
        except FinalizationError as e:
            return Response(
                {"code": "finalization_error", "message": str(e)},
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )

        return Response(InvoiceSerializer(invoice).data)
