"""Privacy-friendly first-party visit tracking (server side, no third-party scripts)."""
import logging
import re
import uuid
from urllib.parse import urlparse

from django.conf import settings

log = logging.getLogger("payments")

# URL path -> stored page name
TRACKED = {
    "/": "index.html", "/index.html": "index.html", "/about.html": "about.html", "/package.html": "package.html",
    "/form.html": "form.html", "/form2.html": "form2.html", "/calc.html": "calc.html",
    "/pricing.html": "pricing.html", "/payment-return.html": "payment-return.html",
}
BOT_RE = re.compile(r"bot|crawl|spider|slurp|facebookexternalhit|preview|monitor|uptime|headless|lighthouse|"
                    r"python-requests|curl/|wget|httpclient|okhttp|axios|go-http|java/|vercel", re.I)
COOKIE = "vid"
ONE_YEAR = 60 * 60 * 24 * 365


def parse_device(ua):
    u = ua.lower()
    if "ipad" in u or "tablet" in u or ("android" in u and "mobile" not in u):
        return "tablet"
    if "mobi" in u or "iphone" in u or "android" in u:
        return "mobile"
    return "desktop"


def parse_browser(ua):
    if "Edg/" in ua or "EdgA/" in ua:
        return "Edge"
    if "OPR/" in ua or "Opera" in ua:
        return "Opera"
    if "SamsungBrowser" in ua:
        return "Samsung"
    if "Firefox/" in ua or "FxiOS" in ua:
        return "Firefox"
    if "Chrome/" in ua or "CriOS" in ua:
        return "Chrome"
    if "Safari/" in ua:
        return "Safari"
    return "Other"


def referrer_label(request):
    utm = request.GET.get("utm_source", "").strip().lower()[:60]
    if utm:
        return "utm:" + utm
    ref = request.META.get("HTTP_REFERER", "")
    if not ref:
        return ""
    host = (urlparse(ref).hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    own = request.get_host().split(":")[0].lower()
    if own.startswith("www."):
        own = own[4:]
    return "" if host == own else host[:120]


def package_detail(request):
    pkg = re.sub(r"[^a-z]", "", request.GET.get("pkg", "").lower())[:12]
    weeks = re.sub(r"\D", "", request.GET.get("weeks", ""))[:2]
    return f"{pkg}-{weeks}" if pkg and weeks else pkg


class VisitTrackingMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        try:
            name = TRACKED.get(request.path)
            if name and request.method == "GET" and response.status_code == 200:
                ua = request.META.get("HTTP_USER_AGENT", "")
                if ua and not BOT_RE.search(ua) and request.META.get("HTTP_SEC_PURPOSE", "") != "prefetch":
                    self._record(request, response, name, ua)
        except Exception:   # tracking must never break a page
            log.exception("visit tracking failed")
        return response

    def _record(self, request, response, name, ua):
        from .models import Visit
        vid = request.COOKIES.get(COOKIE, "")
        if not re.fullmatch(r"[0-9a-f]{32}", vid):
            vid = uuid.uuid4().hex
            response.set_cookie(COOKIE, vid, max_age=ONE_YEAR, samesite="Lax", httponly=True,
                                secure=not settings.DEBUG)
        country = request.META.get("HTTP_X_VERCEL_IP_COUNTRY", "")[:2].upper()
        Visit.objects.create(
            visitor_id=vid, path=name,
            detail=package_detail(request) if name == "package.html" else "",
            referrer=referrer_label(request), device=parse_device(ua), browser=parse_browser(ua),
            country=country if country.isalpha() else "",
        )
