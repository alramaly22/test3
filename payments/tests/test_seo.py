from decimal import Decimal

from django.test import TestCase

from payments.models import Package


class SeoTests(TestCase):
    def test_index_has_seo_head_and_jsonld_with_db_prices(self):
        Package.objects.filter(code="gold", weeks=12).update(price=Decimal("3000.00"))
        r = self.client.get("/")
        h = r.content.decode()
        self.assertIn('rel="canonical"', h)
        self.assertIn('property="og:title"', h)
        self.assertIn("application/ld+json", h)
        self.assertIn('"price": "3000.00"', h)
        self.assertIn('lang="ar" dir="rtl"', h)

    def test_private_pages_are_noindex(self):
        self.assertIn("noindex", self.client.get("/payment-return.html").content.decode())
        self.assertEqual(self.client.get("/dashboard/").headers.get("X-Robots-Tag"), "noindex, nofollow")
        self.assertEqual(self.client.get("/api/packages/").headers.get("X-Robots-Tag"), "noindex, nofollow")

    def test_robots_and_sitemap(self):
        self.assertIn("Sitemap:", self.client.get("/robots.txt").content.decode())
        x = self.client.get("/sitemap.xml").content.decode()
        self.assertIn("<urlset", x)
        self.assertIn("package.html?pkg=gold", x)
        self.assertNotIn("form.html", x)

    def test_css_js_are_versioned(self):
        self.assertRegex(self.client.get("/").content.decode(), r'css/theme\.css\?v=[0-9a-f]{8}')

    def test_img_tags_with_html_inside_onerror_are_not_broken(self):
        h = self.client.get("/").content.decode()
        self.assertIn("this.outerHTML='<span>Assem<br>Altamimy</span>'\"", h)
