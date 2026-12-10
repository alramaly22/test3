"""Order/payment business logic. The gateway is the ONLY source of truth for 'paid'."""
import logging
from decimal import Decimal

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from . import fawaterk
from .models import Order, Package

log = logging.getLogger("payments")


class CheckoutError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def create_checkout(package_code, weeks, name, email, phone, base_url):
    """Create a PENDING order from SERVER-side package data and a Fawaterk payment for it."""
    try:
        pkg = Package.objects.get(code=package_code, weeks=weeks)
    except Package.DoesNotExist:
        raise CheckoutError("not_found", "Package not found")
    if not pkg.is_active:
        raise CheckoutError("inactive", "Package is not available")
    if not pkg.purchasable:
        raise CheckoutError("no_price", "Online payment is not available for this package yet")

    order = Order.objects.create(
        package=pkg, package_name=pkg.name, weeks=pkg.weeks, amount=pkg.price, currency=pkg.currency,
        customer_name=name, customer_email=email, customer_phone=phone,
    )
    root = settings.SITE_URL or base_url.rstrip("/")
    ret = f"{root}/payment-return.html?order={order.public_id}"
    try:
        gp = fawaterk.create_payment(order, success_url=ret + "&r=success", fail_url=ret + "&r=fail")
    except fawaterk.GatewayError as e:
        order.status = Order.Status.FAILED
        order.gateway_error = str(e)[:300]
        order.save(update_fields=["status", "gateway_error"])
        log.warning("create payment failed order=%s err=%s", order.public_id, e)
        raise CheckoutError("gateway", "Could not start the payment, please try again")
    order.gateway_invoice_id, order.gateway_invoice_key, order.payment_url = gp.invoice_id, gp.invoice_key, gp.payment_url
    order.save(update_fields=["gateway_invoice_id", "gateway_invoice_key", "payment_url"])
    return order


def verify_order(order_id):
    """Ask Fawaterk (authenticated, server-to-server) for the real status and apply it.

    Returns the refreshed Order. Raises GatewayError if the gateway can't be reached
    (callers must NOT treat that as paid or failed). The HTTP call happens outside the DB lock.
    """
    order = Order.objects.get(pk=order_id)
    if order.status == Order.Status.PAID or not order.gateway_invoice_id:
        return order
    tx = fawaterk.get_transaction(order.gateway_invoice_id)   # may raise GatewayError
    with transaction.atomic():
        order = Order.objects.select_for_update().get(pk=order_id)
        if order.status == Order.Status.PAID:      # PAID is terminal: never downgraded
            return order
        order.last_checked_at = timezone.now()
        fields = ["last_checked_at"]
        if tx.status == "PAID":
            if (tx.amount is not None and tx.amount != order.amount) or (tx.currency and tx.currency != order.currency):
                order.gateway_error = "amount/currency mismatch - needs manual review"
                fields.append("gateway_error")
                log.error("MISMATCH order=%s expected=%s %s got=%s %s", order.public_id, order.amount, order.currency, tx.amount, tx.currency)
            else:
                order.status, order.paid_at, order.gateway_error = Order.Status.PAID, timezone.now(), ""
                fields += ["status", "paid_at", "gateway_error"]
        elif tx.status in ("FAILED", "CANCELLED"):
            order.status = Order.Status.FAILED if tx.status == "FAILED" else Order.Status.CANCELLED
            fields.append("status")
        order.save(update_fields=fields)
        return order
