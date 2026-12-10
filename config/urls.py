from django.contrib import admin
from django.urls import include, path

admin.site.site_header = "Assem Altamimy – Admin"
admin.site.site_title = "Assem Altamimy"
admin.site.index_title = "Packages, orders & clients"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("dashboard/", include("analytics.urls")),
    path("", include("payments.urls")),
]


def not_found(request, exception=None):
    from pathlib import Path
    from django.conf import settings
    from django.http import HttpResponseNotFound
    return HttpResponseNotFound((Path(settings.BASE_DIR) / "pages" / "404.html").read_text(encoding="utf8"))


handler404 = not_found
