import logging

from django.db import transaction

from apps.billing.models import Invoice, InvoiceDailyCost, InvoiceLine
from apps.billing.services.generate_invoice import (
    InvoiceGenerationError,
    generate_invoice,
)

logger = logging.getLogger(__name__)


class RecalculationError(Exception):
    pass


def recalculate_invoice(
    *,
    invoice_id: int,
    force: bool = False,
    autofill_missing_days: bool = False,
) -> Invoice:
    invoice = Invoice.objects.select_related("billing_account").get(pk=invoice_id)

    if invoice.status != Invoice.InvoiceStatus.DRAFT:
        raise RecalculationError("Only draft invoices can be recalculated.")

    with transaction.atomic():
        InvoiceDailyCost.objects.filter(invoice=invoice).delete()
        InvoiceLine.objects.filter(invoice=invoice).delete()
        invoice.delete()

    new_invoice = generate_invoice(
        billing_account_id=invoice.billing_account_id,
        period_start=invoice.period_start,
        period_end=invoice.period_end,
        force=force,
        autofill_missing_days=autofill_missing_days,
    )

    logger.info("Recalculated invoice %s -> %s", invoice_id, new_invoice.pk)
    return new_invoice
