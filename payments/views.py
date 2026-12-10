import hashlib
import json
import logging
import re
import uuid
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.http import Http404, HttpResponse, HttpResponseRedirect, JsonResponse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt, ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_POST

from . import fawaterk, seo, services
from .models import FormSubmission, Order, Package, WebhookEvent

log = logging.getLogger("payments")
PAGES_DIR = Path(settings.BASE_DIR) / "pages"
PUBLIC_PAGES = {"index", "about", "package", "form2", "calc", "pricing", "payment_return"}
PHONE_RE = re.compile(r"^\+?[0-9 ()\-]{7,20}$")
STATUS_POLL_MIN_SECONDS = 3


def _read_page(name):
    f = PAGES_DIR / f"{name}.html"
    if not f.is_file():
        raise Http404
    return f.read_text(encoding="utf8")


def _html(text):
    r = HttpResponse(text, content_type="text/html; charset=utf-8")
    r["Cache-Control"] = "no-store"
    return r


def _json_body(request, max_bytes=65536):
    if len(request.body) > max_bytes:
        raise ValueError("too large")
    d = json.loads(request.body.decode("utf8") or "{}")
    if not isinstance(d, dict):
        raise ValueError("not an object")
    return d


def _err(code, message, status=400):
    return JsonResponse({"ok": False, "error": code, "message": message}, status=status)


# ------------------------------------------------------------------ pages
def _loader(name):
    def load():
        f = PAGES_DIR / f"{name}.html"
        if not f.is_file():
            raise Http404
        return f.read_text(encoding="utf8"), f.stat().st_mtime_ns
    return load


@ensure_csrf_cookie
def page(request, name="index"):
    if name not in PUBLIC_PAGES:
        raise Http404
    return _html(seo.render(name, _loader(name), request))


@ensure_csrf_cookie
def form_page(request):
    """The questionnaire. Opens ONLY for an order the server has verified as PAID."""
    raw = request.GET.get("order", "")
    try:
        order = Order.objects.get(public_id=uuid.UUID(raw))
    except (ValueError, Order.DoesNotExist):
        return HttpResponseRedirect("/index.html#packages")
    if not order.is_paid:
        return HttpResponseRedirect(f"/payment-return.html?order={order.public_id}")
    return _html(seo.render("form", _loader("form"), request))


# ------------------------------------------------------------------ packages (prices come from the DB)
@require_GET
def packages_api(request):
    out = [{
        "code": p.code, "weeks": p.weeks, "name": p.name,
        "price": str(p.price) if p.price is not None else None,
        "old_price": str(p.old_price) if p.discount else None,
        "currency": p.currency, "purchasable": p.purchasable,
    } for p in Package.objects.filter(is_visible=True)]
    r = JsonResponse({"packages": out})
    r["Cache-Control"] = "no-store"
    return r


# ------------------------------------------------------------------ checkout
@require_POST
def checkout(request):
    try:
        d = _json_body(request)
        code = str(d.get("package", ""))
        weeks = int(d.get("weeks"))
        name = str(d.get("name", "")).strip()
        email = str(d.get("email", "")).strip()
        phone = str(d.get("phone", "")).strip()
    except (ValueError, TypeError):
        return _err("bad_request", "Invalid request")
    # NOTE: any price / currency / amount the browser may send is deliberately ignored.
    if not (2 <= len(name) <= 100):
        return _err("name", "Please enter your name")
    try:
        validate_email(email)
    except ValidationError:
        return _err("email", "Please enter a valid email")
    if not PHONE_RE.match(phone):
        return _err("phone", "Please enter a valid phone number")
    try:
        order = services.create_checkout(code, weeks, name, email, phone, request.build_absolute_uri("/"))
    except services.CheckoutError as e:
        status = {"not_found": 404, "inactive": 409, "no_price": 409, "gateway": 502}.get(e.code, 400)
        return _err(e.code, str(e), status)
    return JsonResponse({"ok": True, "order": str(order.public_id), "payment_url": order.payment_url})


# ------------------------------------------------------------------ order status (return page polls this)
@require_GET
@never_cache
def order_status(request, order_id):
    try:
        order = Order.objects.get(public_id=order_id)
    except Order.DoesNotExist:
        raise Http404
    if order.status == Order.Status.PENDING and order.gateway_invoice_id:
        due = not order.last_checked_at or (timezone.now() - order.last_checked_at).total_seconds() >= STATUS_POLL_MIN_SECONDS
        if due:
            try:
                order = services.verify_order(order.pk)
            except fawaterk.GatewayError as e:
                log.warning("status verify failed order=%s err=%s", order.public_id, e)
    body = {"status": order.status}
    if order.is_paid:
        body["form_url"] = f"/form.html?order={order.public_id}"
    return JsonResponse(body)


# ------------------------------------------------------------------ questionnaire submission
def _clean_value(v):
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return v
    if isinstance(v, list):
        return [str(x)[:500] for x in v[:50]]
    return str(v)[:4000]


@require_POST
def form_submit(request, order_id):
    try:
        order = Order.objects.get(public_id=order_id)
    except Order.DoesNotExist:
        raise Http404
    if not order.is_paid:
        return _err("not_paid", "Payment is not confirmed", 403)
    try:
        d = _json_body(request)
        fields = d.get("fields")
        if not isinstance(fields, dict) or len(fields) > 80:
            raise ValueError
    except (ValueError, TypeError):
        return _err("bad_request", "Invalid request")
    data = {str(k)[:80]: _clean_value(v) for k, v in fields.items()}
    # the package always comes from the paid order, never from what the browser says
    data["package (from paid order)"] = f"{order.package_name} - {order.weeks} weeks"
    sub, created = FormSubmission.objects.get_or_create(order=order, defaults={"data": data})
    if not created:
        sub.data = data
        sub.save(update_fields=["data", "updated_at"])
    return JsonResponse({"ok": True})


# ------------------------------------------------------------------ webhook
def _parse_webhook(request):
    ct = request.META.get("CONTENT_TYPE", "")
    if "json" in ct or request.body[:1] in (b"{", b"["):
        d = json.loads(request.body.decode("utf8") or "{}")
        if not isinstance(d, dict):
            raise ValueError
        return d
    return request.POST.dict()


def _payload_order_id(p):
    pl = p.get("pay_load")
    if isinstance(pl, str):
        try:
            pl = json.loads(pl)
        except ValueError:
            pl = None
    if isinstance(pl, dict):
        try:
            return uuid.UUID(str(pl.get("order")))
        except ValueError:
            return None
    return None


def _match_order(p, etype):
    ids = [p.get("invoice_id")] if etype != "cancelled" else [p.get("transactionId"), p.get("referenceId")]
    for i in ids:
        if i not in (None, ""):
            o = Order.objects.filter(gateway_invoice_id=str(i)).first()
            if o:
                return o
    oid = _payload_order_id(p)
    return Order.objects.filter(public_id=oid).first() if oid else None


@csrf_exempt
@require_POST
def fawaterk_webhook(request):
    """Webhook receiver. The payload is only a TRIGGER: the real status always comes from
    a server-to-server call to Fawaterk (services.verify_order)."""
    try:
        p = _parse_webhook(request)
    except (ValueError, UnicodeDecodeError):
        return _err("bad_request", "Invalid payload")
    etype = fawaterk.webhook_event_type(p)
    if etype == "refund":
        return JsonResponse({"ok": True, "ignored": "refund"})
    if etype == "unknown":
        return _err("bad_request", "Unknown event")

    sig_ok = fawaterk.webhook_signature_ok(p, etype)
    if etype in ("paid", "cancelled") and not sig_ok:
        log.warning("webhook rejected: bad signature type=%s", etype)   # payload deliberately not logged
        return _err("bad_signature", "Invalid signature", 403)

    order = _match_order(p, etype)
    if not order:
        return _err("unknown_order", "Order not found", 404)

    ident = p.get("invoice_id") or p.get("referenceId") or p.get("transactionId") or ""
    marker = p.get("invoice_status") or p.get("status") or p.get("referenceNumber") or ""
    key = f"{etype}:{ident}:{marker}"[:200]
    safe_payload = {k: v for k, v in p.items() if k.lower() not in ("hashkey", "hash_key", "transaction_hash_key", "api_key")}
    ev, _ = WebhookEvent.objects.get_or_create(
        event_key=key,
        defaults={"event_type": etype, "order": order, "signature_valid": sig_ok, "payload": safe_payload},
    )
    if ev.processed:
        return JsonResponse({"ok": True, "duplicate": True})
    try:
        order = services.verify_order(order.pk)
    except fawaterk.GatewayError as e:
        ev.note = f"verification failed: {e}"[:300]
        ev.save(update_fields=["note"])
        return _err("verify_failed", "Could not verify with gateway, retry later", 503)
    ev.processed, ev.note = True, f"order -> {order.status}"
    ev.save(update_fields=["processed", "note"])
    return JsonResponse({"ok": True, "status": order.status})
