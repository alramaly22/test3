import hashlib
import hmac
import json
import uuid
from decimal import Decimal
from unittest import mock

from django.test import Client, TestCase, override_settings

from payments import fawaterk
from payments.models import FormSubmission, Order, Package, WebhookEvent

HASH_KEY = "test-hash-key"
CFG = {
    "CLIENT_ID": "cid", "CLIENT_SECRET": "secret", "API_KEY": HASH_KEY, "PROVIDER_KEY": "pk",
    "TOKEN_URL": "https://gw.test/oauth/token", "BASE_URL": "https://gw.test", "TIMEOUT": 5,
}


class Resp:
    def __init__(self, status=200, data=None):
        self.status_code, self._d = status, data if data is not None else {}

    def json(self):
        return self._d


class FakeGateway:
    """Stands in for `requests.post`. Set .tx to control what the status API says."""

    def __init__(self):
        self.calls = []
        self.create_status = 200
        self.tx = {"status": "success", "data": {"status_text": "pending", "amount": "1500.00", "currency": "EGP"}}
        self.token_401_once = False

    def __call__(self, url, **kw):
        self.calls.append((url, kw))
        if url.endswith("/oauth/token"):
            return Resp(200, {"access_token": "tok", "expires_in": 3600})
        if self.token_401_once:
            self.token_401_once = False
            return Resp(401)
        if url.endswith(fawaterk.ENDPOINT_CREATE):
            if self.create_status != 200:
                return Resp(self.create_status, {"message": "boom"})
            return Resp(200, {"status": "success", "data": {"url": "https://pay.test/i/1", "invoice_id": 777, "invoice_key": "ik"}})
        if url.endswith(fawaterk.ENDPOINT_STATUS):
            return Resp(200, self.tx)
        raise AssertionError("unexpected url " + url)

    def status_calls(self):
        return [c for c in self.calls if c[0].endswith(fawaterk.ENDPOINT_STATUS)]

    def set_status(self, text, amount="1500.00", currency="EGP"):
        self.tx = {"status": "success", "data": {"status_text": text, "amount": amount, "currency": currency}}


def sign(msg):
    return hmac.new(HASH_KEY.encode(), msg.encode(), hashlib.sha256).hexdigest()


def paid_payload(order, **over):
    p = {"invoice_id": order.gateway_invoice_id, "invoice_key": "ik", "payment_method": "Visa/Mastercard",
         "invoice_status": "paid", "pay_load": {"order": str(order.public_id)}, "referenceNumber": "R1"}
    p["hashKey"] = sign(f"InvoiceId={p['invoice_id']}&InvoiceKey=ik&PaymentMethod=Visa/Mastercard")
    p.update(over)
    return p


@override_settings(FAWATERK=CFG, SITE_URL="https://site.test")
class Base(TestCase):
    def setUp(self):
        fawaterk.reset_token_cache()
        self.gw = FakeGateway()
        patcher = mock.patch("payments.fawaterk.requests.post", self.gw)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.c = Client(enforce_csrf_checks=False)
        # tests pin their own prices so they do not depend on the seed values
        Package.objects.filter(code="nutrition", weeks=12).update(price=Decimal("1500.00"), old_price=None, currency="EGP")
        Package.objects.filter(code="vip", weeks=12).update(price=None, old_price=None)
        self.nutri12 = Package.objects.get(code="nutrition", weeks=12)   # pinned: 1500 EGP

    def post(self, url, body, **kw):
        return self.c.post(url, json.dumps(body), content_type="application/json", **kw)

    def checkout(self, **over):
        body = {"package": "nutrition", "weeks": 12, "name": "Sara Ali", "email": "sara@example.com", "phone": "+201001234567"}
        body.update(over)
        return self.post("/api/payments/checkout/", body)

    def make_order(self, status=Order.Status.PENDING, pkg=None):
        pkg = pkg or self.nutri12
        return Order.objects.create(
            package=pkg, package_name=pkg.name, weeks=pkg.weeks, amount=pkg.price, currency=pkg.currency,
            customer_name="A B", customer_email="a@b.co", customer_phone="+201000000000",
            status=status, gateway_invoice_id=str(uuid.uuid4().int % 10**6))

    def make_pending_with_invoice(self):
        r = self.checkout()
        self.assertEqual(r.status_code, 200, r.content)
        return Order.objects.get(public_id=r.json()["order"])

    def hook(self, payload, url="/api/payments/fawaterk_webhook_json/"):
        return self.post(url, payload)


class CheckoutTests(Base):
    def test_create_payment_success(self):
        r = self.checkout()
        self.assertEqual(r.status_code, 200)
        j = r.json()
        self.assertEqual(j["payment_url"], "https://pay.test/i/1")
        o = Order.objects.get(public_id=j["order"])
        self.assertEqual((o.status, o.amount, o.currency, o.gateway_invoice_id), ("PENDING", Decimal("1500.00"), "EGP", "777"))
        create_call = [c for c in self.gw.calls if c[0].endswith(fawaterk.ENDPOINT_CREATE)][0]
        body = create_call[1]["json"]
        self.assertEqual(body["cart_total"], "1500.00")
        self.assertEqual(body["pay_load"], {"order": str(o.public_id)})
        self.assertIn(str(o.public_id), body["redirection_urls"]["success_url"])
        self.assertEqual(create_call[1]["headers"]["Authorization"], "Bearer tok")

    def test_create_payment_gateway_failure(self):
        self.gw.create_status = 500
        r = self.checkout()
        self.assertEqual(r.status_code, 502)
        o = Order.objects.get()
        self.assertEqual(o.status, "FAILED")
        self.assertNotIn("secret", o.gateway_error)

    def test_price_tampering_from_browser_is_ignored(self):
        r = self.checkout(price=1, amount=1, cartTotal=1, currency="SAR", cart_total="1")
        self.assertEqual(r.status_code, 200)
        o = Order.objects.get()
        self.assertEqual((o.amount, o.currency), (Decimal("1500.00"), "EGP"))

    def test_admin_price_change_is_used_server_side(self):
        Package.objects.filter(pk=self.nutri12.pk).update(price=Decimal("1750.00"), currency="SAR")
        self.checkout()
        o = Order.objects.get()
        self.assertEqual((o.amount, o.currency), (Decimal("1750.00"), "SAR"))
        body = [c for c in self.gw.calls if c[0].endswith(fawaterk.ENDPOINT_CREATE)][0][1]["json"]
        self.assertEqual((body["cart_total"], body["currency"]), ("1750.00", "SAR"))

    def test_unpriced_and_inactive_packages_cannot_be_bought(self):
        r = self.checkout(package="vip", weeks=12)
        self.assertEqual(r.status_code, 409)
        self.assertEqual(r.json()["error"], "no_price")
        Package.objects.filter(pk=self.nutri12.pk).update(is_active=False)
        self.assertEqual(self.checkout().status_code, 409)
        self.assertEqual(self.checkout(package="nope").status_code, 404)
        self.assertEqual(Order.objects.count(), 0)

    def test_input_validation(self):
        self.assertEqual(self.checkout(email="bad").status_code, 400)
        self.assertEqual(self.checkout(phone="abc").status_code, 400)
        self.assertEqual(self.checkout(name="x").status_code, 400)
        self.assertEqual(self.checkout(weeks="x").status_code, 400)

    def test_packages_api_hides_invisible(self):
        Package.objects.filter(pk=self.nutri12.pk).update(is_visible=False)
        j = self.c.get("/api/packages/").json()["packages"]
        self.assertNotIn(("nutrition", 12), [(p["code"], p["weeks"]) for p in j])
        vip = [p for p in j if p["code"] == "vip"][0]
        self.assertIsNone(vip["price"])
        self.assertFalse(vip["purchasable"])

    def test_old_price_is_display_only(self):
        Package.objects.filter(pk=self.nutri12.pk).update(old_price=Decimal("2500.00"))
        j = self.c.get("/api/packages/").json()["packages"]
        n = [p for p in j if p["code"] == "nutrition" and p["weeks"] == 12][0]
        self.assertEqual((n["price"], n["old_price"]), ("1500.00", "2500.00"))
        self.assertEqual(self.checkout().status_code, 200)
        o = Order.objects.latest("id")
        self.assertEqual(o.amount, Decimal("1500.00"))   # charged price, never old_price

    def test_old_price_must_exceed_price(self):
        from django.core.exceptions import ValidationError
        self.nutri12.old_price = Decimal("1000.00")
        with self.assertRaises(ValidationError):
            self.nutri12.full_clean()

    def test_token_refreshed_after_401(self):
        self.gw.token_401_once = True
        self.assertEqual(self.checkout().status_code, 200)
        tokens = [c for c in self.gw.calls if c[0].endswith("/oauth/token")]
        self.assertEqual(len(tokens), 2)


class WebhookTests(Base):
    def test_payment_success_via_signed_webhook_and_server_verification(self):
        o = self.make_pending_with_invoice()
        self.gw.set_status("paid")
        r = self.hook(paid_payload(o))
        self.assertEqual(r.status_code, 200, r.content)
        o.refresh_from_db()
        self.assertEqual(o.status, "PAID")
        self.assertIsNotNone(o.paid_at)
        self.assertEqual(len(self.gw.status_calls()), 1)   # verified with the gateway, not just trusted

    def test_form_encoded_webhook_also_works(self):
        o = self.make_pending_with_invoice()
        self.gw.set_status("paid")
        p = paid_payload(o)
        p["pay_load"] = json.dumps(p["pay_load"])
        r = self.c.post("/api/payments/fawaterk-webhook/", p)
        self.assertEqual(r.status_code, 200, r.content)
        o.refresh_from_db()
        self.assertEqual(o.status, "PAID")

    def test_duplicate_webhook_processed_once(self):
        o = self.make_pending_with_invoice()
        self.gw.set_status("paid")
        p = paid_payload(o)
        self.assertEqual(self.hook(p).status_code, 200)
        r2 = self.hook(p)
        self.assertEqual(r2.status_code, 200)
        self.assertTrue(r2.json().get("duplicate"))
        self.assertEqual(WebhookEvent.objects.count(), 1)
        self.assertEqual(len(self.gw.status_calls()), 1)

    def test_invalid_signature_rejected(self):
        o = self.make_pending_with_invoice()
        self.gw.set_status("paid")
        r = self.hook(paid_payload(o, hashKey="deadbeef"))
        self.assertEqual(r.status_code, 403)
        r = self.hook({k: v for k, v in paid_payload(o).items() if k != "hashKey"})
        self.assertEqual(r.status_code, 403)
        # tampered field -> signature no longer matches
        r = self.hook(paid_payload(o, invoice_key="other"))
        self.assertEqual(r.status_code, 403)
        o.refresh_from_db()
        self.assertEqual(o.status, "PENDING")
        self.assertEqual(WebhookEvent.objects.count(), 0)
        self.assertEqual(len(self.gw.status_calls()), 0)

    def test_signed_paid_webhook_but_gateway_says_pending_stays_pending(self):
        o = self.make_pending_with_invoice()
        self.gw.set_status("pending")
        self.assertEqual(self.hook(paid_payload(o)).status_code, 200)
        o.refresh_from_db()
        self.assertEqual(o.status, "PENDING")

    def test_gateway_unreachable_returns_503_and_event_is_retryable(self):
        o = self.make_pending_with_invoice()
        real = self.gw.__call__
        self.gw.tx = None
        with mock.patch.object(fawaterk, "get_transaction", side_effect=fawaterk.GatewayError("down")):
            r = self.hook(paid_payload(o))
        self.assertEqual(r.status_code, 503)
        self.assertFalse(WebhookEvent.objects.get().processed)
        self.gw.set_status("paid")
        self.assertEqual(self.hook(paid_payload(o)).status_code, 200)   # Fawaterk retry
        o.refresh_from_db()
        self.assertEqual(o.status, "PAID")

    def test_amount_mismatch_is_not_marked_paid(self):
        o = self.make_pending_with_invoice()
        self.gw.set_status("paid", amount="1.00")
        self.hook(paid_payload(o))
        o.refresh_from_db()
        self.assertEqual(o.status, "PENDING")
        self.assertIn("mismatch", o.gateway_error)

    def test_currency_mismatch_is_not_marked_paid(self):
        o = self.make_pending_with_invoice()
        self.gw.set_status("paid", currency="USD")
        self.hook(paid_payload(o))
        o.refresh_from_db()
        self.assertEqual(o.status, "PENDING")

    def test_payment_failure(self):
        o = self.make_pending_with_invoice()
        self.gw.set_status("failed")
        r = self.hook({"invoice_id": o.gateway_invoice_id, "invoice_key": "ik", "payment_method": "x",
                       "errorMessage": "declined", "referenceNumber": "R9", "pay_load": {"order": str(o.public_id)}})
        self.assertEqual(r.status_code, 200)
        o.refresh_from_db()
        self.assertEqual(o.status, "FAILED")

    def test_unsigned_failed_webhook_cannot_fail_a_paid_or_pending_order_on_its_own(self):
        o = self.make_pending_with_invoice()
        self.gw.set_status("pending")           # gateway disagrees with the (unsigned) claim
        self.hook({"invoice_id": o.gateway_invoice_id, "errorMessage": "x", "referenceNumber": "R"})
        o.refresh_from_db()
        self.assertEqual(o.status, "PENDING")

    def test_cancelled_signed_webhook(self):
        o = self.make_pending_with_invoice()
        self.gw.set_status("expired")
        p = {"referenceId": "REF1", "status": "EXPIRED", "paymentMethod": "Fawry",
             "pay_load": json.dumps({"order": str(o.public_id)}), "transactionId": "T1"}
        p["hashKey"] = sign("referenceId=REF1&PaymentMethod=Fawry")
        self.assertEqual(self.hook(p).status_code, 200)
        o.refresh_from_db()
        self.assertEqual(o.status, "CANCELLED")

    def test_paid_is_never_downgraded(self):
        o = self.make_pending_with_invoice()
        self.gw.set_status("paid")
        self.hook(paid_payload(o))
        self.gw.set_status("failed")
        self.hook({"invoice_id": o.gateway_invoice_id, "errorMessage": "late", "referenceNumber": "R2"})
        from payments import services
        services.verify_order(o.pk)
        o.refresh_from_db()
        self.assertEqual(o.status, "PAID")

    def test_unknown_order_and_garbage(self):
        p = paid_payload(self.make_order(), invoice_id="999999999")
        p["hashKey"] = sign("InvoiceId=999999999&InvoiceKey=ik&PaymentMethod=Visa/Mastercard")
        p["pay_load"] = {}
        self.assertEqual(self.hook(p).status_code, 404)
        self.assertEqual(self.post("/api/payments/fawaterk_webhook_json/", {"x": 1}).status_code, 400)
        self.assertEqual(self.c.get("/api/payments/fawaterk_webhook_json/").status_code, 405)


class ReturnAndFormTests(Base):
    def test_success_redirect_alone_is_not_proof_of_payment(self):
        o = self.make_pending_with_invoice()
        self.gw.set_status("pending")
        j = self.c.get(f"/api/payments/orders/{o.public_id}/status/?r=success").json()
        self.assertEqual(j["status"], "PENDING")
        self.assertNotIn("form_url", j)
        o.refresh_from_db()
        self.assertEqual(o.status, "PENDING")

    def test_status_poll_confirms_with_gateway_and_returns_form_url(self):
        o = self.make_pending_with_invoice()
        self.gw.set_status("paid")
        j = self.c.get(f"/api/payments/orders/{o.public_id}/status/").json()
        self.assertEqual(j["status"], "PAID")
        self.assertEqual(j["form_url"], f"/form.html?order={o.public_id}")

    def test_form_page_blocked_before_payment(self):
        o = self.make_pending_with_invoice()
        for url in ("/form.html", "/form.html?order=garbage", f"/form.html?order={uuid.uuid4()}"):
            r = self.c.get(url)
            self.assertEqual((r.status_code, r["Location"]), (302, "/index.html#packages"), url)
        r = self.c.get(f"/form.html?order={o.public_id}")
        self.assertEqual(r.status_code, 302)
        self.assertIn("/payment-return.html", r["Location"])
        for st in ("FAILED", "CANCELLED"):
            Order.objects.filter(pk=o.pk).update(status=st)
            self.assertEqual(self.c.get(f"/form.html?order={o.public_id}").status_code, 302)

    def test_form_page_opens_after_verified_payment(self):
        o = self.make_order(status=Order.Status.PAID)
        r = self.c.get(f"/form.html?order={o.public_id}")
        self.assertEqual(r.status_code, 200)
        self.assertIn(b"msform", r.content)

    def test_form_submit_requires_paid_order(self):
        o = self.make_order()
        r = self.post(f"/api/payments/orders/{o.public_id}/form/", {"fields": {"Name": "x"}})
        self.assertEqual(r.status_code, 403)
        self.assertEqual(FormSubmission.objects.count(), 0)

    def test_form_is_linked_to_the_right_order_and_package(self):
        a = self.make_order(status=Order.Status.PAID)
        b = self.make_order(status=Order.Status.PAID, pkg=Package.objects.get(code="gold", weeks=12))
        r = self.post(f"/api/payments/orders/{b.public_id}/form/",
                      {"fields": {"Name": "Sara", "Proteins": ["Eggs", "Salmon"]}, "package": "vip", "order": str(a.public_id)})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(FormSubmission.objects.count(), 1)
        sub = FormSubmission.objects.get()
        self.assertEqual(sub.order, b)
        self.assertFalse(hasattr(a, "submission") and FormSubmission.objects.filter(order=a).exists())
        self.assertEqual(sub.data["Name"], "Sara")
        self.assertEqual(sub.data["package (from paid order)"], "Golden Package - 12 weeks")
        # re-submitting updates, never duplicates
        self.post(f"/api/payments/orders/{b.public_id}/form/", {"fields": {"Name": "Sara 2"}})
        self.assertEqual(FormSubmission.objects.count(), 1)
        self.assertEqual(FormSubmission.objects.get().data["Name"], "Sara 2")

    def test_form_submit_rejects_bad_body(self):
        o = self.make_order(status=Order.Status.PAID)
        self.assertEqual(self.post(f"/api/payments/orders/{o.public_id}/form/", {"fields": "x"}).status_code, 400)
        self.assertEqual(self.post(f"/api/payments/orders/{uuid.uuid4()}/form/", {"fields": {}}).status_code, 404)

    def test_csrf_enforced_on_checkout(self):
        c = Client(enforce_csrf_checks=True)
        r = c.post("/api/payments/checkout/", "{}", content_type="application/json")
        self.assertEqual(r.status_code, 403)


class PagesTests(Base):
    def test_public_pages_render(self):
        for u in ("/", "/index.html", "/about.html", "/package.html", "/form2.html", "/calc.html", "/payment-return.html"):
            self.assertEqual(self.c.get(u).status_code, 200, u)
        self.assertEqual(self.c.get("/pages/form.html").status_code, 404)
        self.assertIn("csrftoken", self.c.get("/package.html").cookies)

    def test_form_html_not_reachable_as_static_file(self):
        # whitenoise root only exposes css/ js/ image/
        r = self.c.get("/form.html")
        self.assertEqual(r.status_code, 302)
