import uuid
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import Client, TestCase
from django.utils import timezone

from analytics import stats
from analytics.models import Visit
from payments.models import FormSubmission, Order, Package

UA = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 Version/17.0 Mobile/15E148 Safari/604.1"


class TrackingTests(TestCase):
    def test_page_view_recorded_with_cookie_and_no_ip(self):
        c = Client()
        r = c.get("/index.html", HTTP_USER_AGENT=UA, HTTP_REFERER="https://l.instagram.com/x", HTTP_X_VERCEL_IP_COUNTRY="eg")
        v = Visit.objects.get()
        self.assertEqual((v.path, v.device, v.browser, v.referrer, v.country), ("index.html", "mobile", "Safari", "l.instagram.com", "EG"))
        self.assertIn("vid", r.cookies)
        self.assertTrue(r.cookies["vid"]["httponly"])
        self.assertEqual(len(v.visitor_id), 32)
        self.assertFalse({f.name for f in Visit._meta.fields} & {"ip", "ip_address", "user_agent"})
        c.get("/about.html", HTTP_USER_AGENT=UA)                       # same browser -> same visitor id
        self.assertEqual(Visit.objects.values("visitor_id").distinct().count(), 1)

    def test_forged_cookie_is_replaced_and_internal_referrer_ignored(self):
        c = Client()
        c.cookies["vid"] = "<script>"
        r = c.get("/", HTTP_USER_AGENT=UA, HTTP_REFERER="http://testserver/package.html")
        v = Visit.objects.get()
        self.assertRegex(v.visitor_id, r"^[0-9a-f]{32}$")
        self.assertEqual(v.referrer, "")
        self.assertIn("vid", r.cookies)

    def test_utm_and_package_detail(self):
        Client().get("/package.html?pkg=gold&weeks=12&utm_source=TikTok", HTTP_USER_AGENT=UA)
        v = Visit.objects.get()
        self.assertEqual((v.detail, v.referrer), ("gold-12", "utm:tiktok"))

    def test_bots_api_admin_redirects_and_missing_ua_not_recorded(self):
        c = Client()
        c.get("/index.html", HTTP_USER_AGENT="Mozilla/5.0 (compatible; Googlebot/2.1)")
        c.get("/index.html", HTTP_USER_AGENT="python-requests/2.31")
        c.get("/index.html")
        c.get("/api/packages/", HTTP_USER_AGENT=UA)
        c.get("/admin/login/", HTTP_USER_AGENT=UA)
        c.get("/form.html", HTTP_USER_AGENT=UA)                         # 302 (not paid) -> not a page view
        c.get("/nope.html", HTTP_USER_AGENT=UA)
        self.assertEqual(Visit.objects.count(), 0)

    def test_tracking_failure_never_breaks_the_page(self):
        from unittest import mock
        with mock.patch("analytics.models.Visit.objects.create", side_effect=RuntimeError("db down")):
            self.assertEqual(Client().get("/index.html", HTTP_USER_AGENT=UA).status_code, 200)


class DashboardBase(TestCase):
    def setUp(self):
        self.staff = User.objects.create_user("boss", password="pw", is_staff=True)
        self.user = User.objects.create_user("client", password="pw")
        self.c = Client()
        self.c.force_login(self.staff)
        self.nutri = Package.objects.get(code="nutrition", weeks=12)

    def order(self, status="PAID", amount="1500.00", currency="EGP", name="Sara Ali", phone="01001234567", paid=True, pkg=None):
        pkg = pkg or self.nutri
        return Order.objects.create(
            package=pkg, package_name=pkg.name, weeks=pkg.weeks, amount=Decimal(amount), currency=currency,
            customer_name=name, customer_email="s@example.com", customer_phone=phone, status=status,
            gateway_invoice_id=str(uuid.uuid4().int % 10**7), paid_at=timezone.now() if status == "PAID" and paid else None)

    def visit(self, vid, path="index.html", ago=timedelta(hours=1), **kw):
        v = Visit.objects.create(visitor_id=vid * 32 if len(vid) == 1 else vid, path=path, **kw)
        Visit.objects.filter(pk=v.pk).update(created_at=timezone.now() - ago)


class AccessTests(DashboardBase):
    def test_login_required_and_staff_only(self):
        o = self.order()
        urls = ["/dashboard/", "/dashboard/orders/", f"/dashboard/orders/{o.public_id}/", "/dashboard/orders/?export=csv"]
        for u in urls:
            r = Client().get(u)
            self.assertEqual(r.status_code, 302, u)
            self.assertIn("/admin/login/", r["Location"])
        regular = Client()
        regular.force_login(self.user)
        for u in urls:
            self.assertEqual(regular.get(u).status_code, 302, u)
        for u in urls:
            self.assertEqual(self.c.get(u).status_code, 200, u)

    def test_dashboard_not_cached(self):
        self.assertIn("no-store", self.c.get("/dashboard/")["Cache-Control"])


class StatsTests(DashboardBase):
    def test_overview_numbers(self):
        self.visit("a"); self.visit("a", "package.html", detail="gold-12"); self.visit("b", "package.html", detail="gold-12")
        self.visit("c", ago=timedelta(days=3))
        self.visit("old", ago=timedelta(days=40))                        # outside a 7-day window
        paid = self.order(); self.order(amount="100.00", currency="SAR", status="PAID")
        self.order(status="PENDING"); self.order(status="FAILED")
        FormSubmission.objects.create(order=paid, data={"x": 1})
        d = stats.overview(7)
        self.assertEqual(d["kpi"]["visitors"]["value"], 3)
        self.assertEqual(d["kpi"]["pageviews"]["value"], 4)
        self.assertEqual(d["kpi"]["orders"]["value"], 4)
        self.assertEqual(d["kpi"]["paid"]["value"], 2)
        rev = {r["currency"]: r["value"] for r in d["revenue_cards"]}
        self.assertEqual((rev["EGP"], rev["SAR"]), (Decimal("1500.00"), Decimal("100.00")))     # never mixed
        self.assertEqual([f["value"] for f in d["funnel"]], [3, 2, 4, 2, 1])
        self.assertEqual(d["kpi"]["conversion"]["value"], round(2 * 100 / 3, 2))
        self.assertEqual(sum(d["series"]["visitors"]), 3)
        self.assertEqual(len(d["series"]["labels"]), 7)
        self.assertEqual(d["packages_viewed"][0]["label"], "gold-12")
        self.assertEqual(d["live"], 0)

    def test_unpaid_orders_never_count_as_revenue(self):
        self.order(status="PENDING"); self.order(status="FAILED"); self.order(status="CANCELLED")
        d = stats.overview(30)
        self.assertEqual({r["currency"]: r["value"] for r in d["revenue_cards"]}, {"EGP": 0})
        self.assertEqual(d["kpi"]["paid"]["value"], 0)

    def test_empty_database_renders(self):
        r = self.c.get("/dashboard/?range=1")
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "لسه مفيش زيارات")

    def test_bad_range_falls_back(self):
        self.assertEqual(self.c.get("/dashboard/?range=abc").status_code, 200)
        self.assertEqual(self.c.get("/dashboard/?range=9999").context["days"], 30)

    def test_live_visitors(self):
        self.visit("a", ago=timedelta(minutes=1)); self.visit("b", ago=timedelta(minutes=30))
        self.assertEqual(stats.overview(7)["live"], 1)

    def test_wa_number(self):
        self.assertEqual(stats.wa_number("01001234567"), "201001234567")
        self.assertEqual(stats.wa_number("+20 100 123 4567"), "201001234567")
        self.assertEqual(stats.wa_number("00966 50 123 4567"), "966501234567")


class OrdersPageTests(DashboardBase):
    def test_filters_and_search(self):
        self.order(name="Alpha One"); self.order(status="PENDING", name="Beta Two")
        self.order(name="Gamma", pkg=Package.objects.get(code="gold", weeks=12), amount="1999.00")
        r = self.c.get("/dashboard/orders/?status=PENDING")
        self.assertEqual([x["o"].customer_name for x in r.context["rows"]], ["Beta Two"])
        r = self.c.get("/dashboard/orders/?q=alpha")
        self.assertEqual(len(r.context["rows"]), 1)
        r = self.c.get("/dashboard/orders/?package=gold")
        self.assertEqual([x["o"].customer_name for x in r.context["rows"]], ["Gamma"])
        self.assertEqual(len(self.c.get("/dashboard/orders/?status=bogus").context["rows"]), 3)

    def test_pagination(self):
        for i in range(30):
            self.order(name=f"C{i}")
        r = self.c.get("/dashboard/orders/")
        self.assertEqual((len(r.context["rows"]), r.context["page"].paginator.num_pages), (25, 2))
        self.assertEqual(len(self.c.get("/dashboard/orders/?page=2").context["rows"]), 5)

    def test_csv_export_and_formula_injection_guard(self):
        self.order(name="=HYPERLINK(\"http://evil\")", phone="+201001234567")
        r = self.c.get("/dashboard/orders/?export=csv&status=PAID")
        body = r.content.decode("utf-8-sig")
        self.assertEqual(r["Content-Type"].split(";")[0], "text/csv")
        self.assertIn("'=HYPERLINK", body)
        self.assertNotIn(",=HYPERLINK", body.replace('"', ""))
        self.assertIn("'+201001234567", body)

    def test_order_detail_shows_answers_and_whatsapp(self):
        o = self.order()
        FormSubmission.objects.create(order=o, data={"Name": "Sara", "Goals": ["Fat loss", "Muscle"]})
        r = self.c.get(f"/dashboard/orders/{o.public_id}/")
        self.assertContains(r, "Fat loss، Muscle")
        self.assertContains(r, "https://wa.me/201001234567")
        self.assertEqual(self.c.get(f"/dashboard/orders/{uuid.uuid4()}/").status_code, 404)
