"""
Fawaterk gateway client (OAuth2 client-credentials, API v3 style).

IMPORTANT – everything that depends on Fawaterk's wire format lives in THIS file only:
  * ENDPOINT_CREATE / ENDPOINT_STATUS paths
  * the request body built in `create_payment()`
  * the response parsing in `_parse_create()` and `parse_transaction()`
  * the webhook signature strings in `webhook_signature_ok()`
The webhook signature strings follow Fawaterk's official "Web Hook" reference page (HMAC-SHA256 with the
vendor hash key). The v3 create/status paths and field names were taken from secondary sources and MUST be
confirmed once against the official v3 docs / a staging transaction (see README, "Verify before going live").

Secrets are never logged.
"""
import hashlib
import hmac
import logging
import threading
import time
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

import requests
from django.conf import settings

log = logging.getLogger("payments")

ENDPOINT_CREATE = "/api/v3/createTransaction"
ENDPOINT_STATUS = "/api/v3/getTransactionData"


class GatewayError(Exception):
    """Fawaterk could not be reached / rejected the request."""


@dataclass
class GatewayPayment:
    payment_url: str
    invoice_id: str
    invoice_key: str = ""


@dataclass
class GatewayTransaction:
    status: str          # normalised: PAID / FAILED / CANCELLED / PENDING
    amount: Decimal | None
    currency: str
    raw_status: str


# ------------------------------------------------------------------ OAuth token
_token = {"value": None, "exp": 0.0}
_lock = threading.Lock()


def _cfg():
    return settings.FAWATERK


def _get_token(force=False):
    with _lock:
        if not force and _token["value"] and time.time() < _token["exp"] - 60:
            return _token["value"]
        c = _cfg()
        if not (c["CLIENT_ID"] and c["CLIENT_SECRET"]):
            raise GatewayError("Fawaterk OAuth credentials are not configured")
        try:
            r = requests.post(
                c["TOKEN_URL"],
                data={"grant_type": "client_credentials", "client_id": c["CLIENT_ID"],
                      "client_secret": c["CLIENT_SECRET"]},
                headers={"Accept": "application/json"},
                timeout=c["TIMEOUT"],
            )
        except requests.RequestException as e:
            raise GatewayError(f"token request failed: {type(e).__name__}") from e
        if r.status_code != 200:
            raise GatewayError(f"token request rejected (HTTP {r.status_code})")
        try:
            j = r.json()
            _token["value"] = j["access_token"]
            _token["exp"] = time.time() + int(j.get("expires_in", 3600))
        except (ValueError, KeyError, TypeError) as e:
            raise GatewayError("token response malformed") from e
        return _token["value"]


def reset_token_cache():
    with _lock:
        _token["value"], _token["exp"] = None, 0.0


def _api(path, body):
    """POST with bearer token; one automatic refresh+retry on 401 (expired token)."""
    c = _cfg()
    for attempt in (1, 2):
        token = _get_token(force=(attempt == 2))
        try:
            r = requests.post(
                c["BASE_URL"] + path, json=body, timeout=c["TIMEOUT"],
                headers={"Authorization": f"Bearer {token}", "Accept": "application/json",
                         "Content-Type": "application/json"},
            )
        except requests.RequestException as e:
            raise GatewayError(f"gateway unreachable: {type(e).__name__}") from e
        if r.status_code == 401 and attempt == 1:
            continue
        break
    if r.status_code >= 400:
        raise GatewayError(f"gateway rejected request (HTTP {r.status_code})")
    try:
        return r.json()
    except ValueError as e:
        raise GatewayError("gateway returned non-JSON") from e


# ------------------------------------------------------------------ create payment
def _split_name(full):
    parts = full.strip().split(None, 1)
    return parts[0], (parts[1] if len(parts) > 1 else parts[0])


def create_payment(order, success_url, fail_url):
    first, last = _split_name(order.customer_name)
    body = {
        "currency": order.currency,
        "cart_total": f"{order.amount:.2f}",
        "customer": {"first_name": first, "last_name": last,
                     "email": order.customer_email, "phone": order.customer_phone},
        "cart_items": [{"name": f"{order.package_name} ({order.weeks}w)",
                        "price": f"{order.amount:.2f}", "quantity": 1}],
        "redirection_urls": {"success_url": success_url, "fail_url": fail_url},
        # echoed back by Fawaterk in webhooks; lets us match an event to our order
        "pay_load": {"order": str(order.public_id)},
    }
    return _parse_create(_api(ENDPOINT_CREATE, body))


def _parse_create(j):
    if not isinstance(j, dict):
        raise GatewayError("unexpected create response")
    st = str(j.get("status", "")).lower()
    if st and st not in ("success", "ok", "true"):
        raise GatewayError("gateway refused to create the payment")
    d = j.get("data") or j.get("result") or {}
    url = d.get("url") or d.get("payment_url") or d.get("redirect_to") or d.get("redirectTo")
    inv = d.get("invoice_id") or d.get("transaction_id") or d.get("intent_key") or d.get("id")
    if not url or not inv:
        raise GatewayError("create response missing payment url / id")
    return GatewayPayment(payment_url=str(url), invoice_id=str(inv), invoice_key=str(d.get("invoice_key", "")))


# ------------------------------------------------------------------ verify status (server-to-server)
_PAID = {"paid", "success", "succeeded", "completed", "captured", "approved"}
_FAILED = {"failed", "fail", "declined", "error", "rejected"}
_CANCELLED = {"cancelled", "canceled", "expired", "void", "voided"}


def _dec(v):
    try:
        return Decimal(str(v)).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError, TypeError):
        return None


def parse_transaction(j):
    d = (j.get("data") or j.get("result") or j) if isinstance(j, dict) else {}
    raw = str(d.get("status_text") or d.get("invoice_status") or d.get("status") or "").strip()
    low = raw.lower()
    status = "PAID" if low in _PAID else "FAILED" if low in _FAILED else "CANCELLED" if low in _CANCELLED else "PENDING"
    amount = None
    for k in ("paid_amount", "amount", "cart_total", "total", "paid"):
        if d.get(k) not in (None, ""):
            amount = _dec(d[k])
            if amount is not None:
                break
    cur = str(d.get("currency") or d.get("paid_currency") or "").upper()
    return GatewayTransaction(status=status, amount=amount, currency=cur, raw_status=raw)


def get_transaction(invoice_id):
    return parse_transaction(_api(ENDPOINT_STATUS, {"id": invoice_id, "invoice_id": invoice_id}))


# ------------------------------------------------------------------ webhook signature
def _hmac(msg):
    key = _cfg()["API_KEY"]
    if not key:
        return None
    return hmac.new(key.encode(), msg.encode(), hashlib.sha256).hexdigest()


def webhook_event_type(p):
    """Classify a webhook payload (Fawaterk 'Web Hook' reference)."""
    if str(p.get("invoice_status", "")).lower() == "paid":
        return "paid"
    if str(p.get("status", "")).upper() == "EXPIRED" or ("referenceId" in p and "invoice_id" not in p):
        return "cancelled"
    if "errorMessage" in p:
        return "failed"
    if "reason" in p and "transactionId" in p and "approvedAt" in p:
        return "refund"
    return "unknown"


def webhook_signature_ok(p, event_type):
    """True only if the payload carries a hashKey that matches our HMAC. Constant-time compare."""
    given = str(p.get("hashKey") or p.get("hash_key") or "")
    if not given:
        return False
    if event_type == "paid":
        msg = f"InvoiceId={p.get('invoice_id', '')}&InvoiceKey={p.get('invoice_key', '')}&PaymentMethod={p.get('payment_method', '')}"
    elif event_type == "cancelled":
        msg = f"referenceId={p.get('referenceId', '')}&PaymentMethod={p.get('paymentMethod', '')}"
    else:
        return False
    expected = _hmac(msg)
    return bool(expected) and hmac.compare_digest(expected, given.lower())
