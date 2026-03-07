import logging

from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from apps.billing.models import Invoice

logger = logging.getLogger(__name__)


class FinalizationError(Exception):
    pass


def _next_invoice_number(year: int) -> str:
    last = (
        Invoice.objects.filter(
            invoice_number__startswith=f"INV-{year}-",
            status=Invoice.InvoiceStatus.FINALIZED,
        )
        .aggregate(max_num=Max("invoice_number"))
        .get("max_num")
    )
    if last is None:
        seq = 1
    else:
        seq = int(last.split("-")[-1]) + 1
    return f"INV-{year}-{seq:06d}"


def finalize_invoice(*, invoice_id: int) -> Invoice:
    with transaction.atomic():
        invoice = Invoice.objects.select_for_update().get(pk=invoice_id)

        if invoice.status != Invoice.InvoiceStatus.DRAFT:
            raise FinalizationError("Only draft invoices can be finalized.")

        now = timezone.now()
        invoice_number = _next_invoice_number(now.year)

        invoice.status = Invoice.InvoiceStatus.FINALIZED
        invoice.finalized_at = now
        invoice.invoice_number = invoice_number
        invoice.save()

    logger.info("Finalized invoice %s as %s", invoice_id, invoice_number)
    return invoice
