from django.urls import path
from django.views.generic import RedirectView

from . import seo, views

urlpatterns = [
    path("", views.page, {"name": "index"}),
    path("index.html", views.page, {"name": "index"}),
    path("about.html", views.page, {"name": "about"}),
    path("package.html", views.page, {"name": "package"}),
    path("form2.html", views.page, {"name": "form2"}),
    path("calc.html", views.page, {"name": "calc"}),
    path("pricing.html", views.page, {"name": "pricing"}),
    path("PRICING.html", RedirectView.as_view(url="/pricing.html", permanent=True)),
    path("form.html", views.form_page),
    path("robots.txt", seo.robots_txt),
    path("sitemap.xml", seo.sitemap_xml),
    path("payment-return.html", views.page, {"name": "payment_return"}),

    path("api/packages/", views.packages_api),
    path("api/payments/checkout/", views.checkout),
    path("api/payments/orders/<uuid:order_id>/status/", views.order_status),
    path("api/payments/orders/<uuid:order_id>/form/", views.form_submit),
    # Fawaterk: a URL containing "_json" makes Fawaterk send the webhook as JSON.
    path("api/payments/fawaterk_webhook_json/", views.fawaterk_webhook),
    path("api/payments/fawaterk-webhook/", views.fawaterk_webhook),
]
