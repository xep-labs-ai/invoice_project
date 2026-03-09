import django_filters
from rest_framework import status
from rest_framework.generics import ListAPIView, get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.billing.api.serializers import (
    GenerateInvoiceSerializer,
    InvoiceDailyCostSerializer,
    InvoiceListSerializer,
    InvoiceSerializer,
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


class InvoiceFilter(django_filters.FilterSet):
    class Meta:
        model = Invoice
        fields = {
            "billing_account": ["exact"],
            "status": ["exact"],
            "period_start": ["exact", "gte", "lte"],
            "period_end": ["exact", "gte", "lte"],
        }


class InvoiceListView(ListAPIView):
    queryset = Invoice.objects.all().order_by("-created_at")
    serializer_class = InvoiceListSerializer
    filterset_class = InvoiceFilter


class GenerateInvoiceView(APIView):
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
    def get(self, request, pk):
        invoice = get_object_or_404(Invoice.objects.prefetch_related("lines"), pk=pk)
        return Response(InvoiceSerializer(invoice).data)


class InvoiceDailyBreakdownView(APIView):
    def get(self, request, pk):
        invoice = get_object_or_404(Invoice, pk=pk)
        daily_costs = InvoiceDailyCost.objects.filter(invoice=invoice).order_by("resource_id", "date")
        serializer = InvoiceDailyCostSerializer(daily_costs, many=True)
        return Response(serializer.data)


class RecalculateInvoiceView(APIView):
    def post(self, request, pk):
        try:
            invoice = recalculate_invoice(
                invoice_id=pk,
                force=request.data.get("force", False),
                autofill_missing_days=request.data.get("autofill_missing_days", False),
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
    def post(self, request, pk):
        try:
            invoice = finalize_invoice(invoice_id=pk)
        except FinalizationError as e:
            return Response(
                {"code": "finalization_error", "message": str(e)},
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )

        return Response(InvoiceSerializer(invoice).data)
