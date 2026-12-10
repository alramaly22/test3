"""Page post-processing (speed + SEO) applied when an HTML page is served.

The files in pages/ stay plain static HTML; this module adds, at serve time:
  * canonical / Open Graph / Twitter / theme-color / robots meta, JSON-LD (prices come from the DB),
  * cache-busting ?v=<hash> on local css/js, non-blocking third-party CSS, hero preload, lazy images.
The transformed static part is cached in memory per (page, file mtime).
"""
import hashlib
import json
import re
from pathlib import Path

from django.conf import settings
from django.http import HttpResponse

PUBLIC = Path(settings.BASE_DIR) / "public"
NOINDEX_PAGES = {"form", "form2", "calc", "pricing", "payment_return"}

NAME_AR, NAME_EN = "عاصم التميمي", "Assem Altamimy"
META = {
    "index": {
        "title": "الكابتن عاصم التميمي | مدرب لياقة وأخصائي تغذية أونلاين",
        "desc": "الكابتن عاصم التميمي، مدرب لياقة وأخصائي تغذية معتمد. خطط تمرين وتغذية مخصصة لك مع متابعة حقيقية حتى توصل لهدفك. اختر باقتك واشترك أونلاين.",
        "path": "/",
    },
    "about": {
        "title": "قصتي | الكابتن عاصم التميمي مدرب لياقة وتغذية",
        "desc": "تعرّف على قصة الكابتن عاصم التميمي، مدرب اللياقة وأخصائي التغذية، وإزاي بيساعدك تغيّر جسمك ونمط حياتك بخطة مخصصة ومتابعة مستمرة.",
        "path": "/about.html",
    },
    "package": {
        "title": "تفاصيل الباقة | الكابتن عاصم التميمي",
        "desc": "تفاصيل باقات الكابتن عاصم التميمي: تغذية فقط، تمرين فقط، الباقة الذهبية وVIP — ما تشمله كل باقة والسعر وطريقة الاشتراك.",
        "path": "/package.html",
    },
}
_cache = {}


def site_url(request):
    base = getattr(settings, "SITE_URL", "") or f"{request.scheme}://{request.get_host()}"
    return base.rstrip("/")


def _asset_version(rel):
    f = PUBLIC / rel
    try:
        st = f.stat()
    except OSError:
        return None
    return hashlib.md5(f"{st.st_mtime_ns}-{st.st_size}".encode()).hexdigest()[:8]


_LOCAL_ASSET = re.compile(r'(<(?:link|script)\b[^>]*?\b(?:href|src)=")((?:css|js)/[^"?#]+\.(?:css|js))(")')
_EXT_CSS = re.compile(r'<link\b(?=[^>]*rel="stylesheet")(?=[^>]*href="https?://)[^>]*>')
_IMG = re.compile(r'<img\b(?:"[^"]*"|\'[^\']*\'|[^>"\'])*>')


def _nonblocking(m):
    tag = m.group(0)
    href = re.search(r'href="([^"]+)"', tag).group(1)
    nb = tag.replace("<link", '<link media="print" onload="this.media=\'all\'"', 1)
    return nb + f'<noscript><link rel="stylesheet" href="{href}"></noscript>'


def _lazy(m):
    tag = m.group(0)
    if "loading=" in tag or "fetchpriority" in tag:
        return tag
    return tag[:-1].rstrip("/").rstrip() + ' loading="lazy" decoding="async">'


def _static_part(name, raw):
    s = raw
    s = _LOCAL_ASSET.sub(lambda m: m.group(1) + m.group(2) + (f"?v={_asset_version(m.group(2))}" if _asset_version(m.group(2)) else "") + m.group(3), s)
    s = _EXT_CSS.sub(_nonblocking, s)
    s = _IMG.sub(_lazy, s)
    if name == "index":
        s = s.replace('<html lang="en">', '<html lang="ar" dir="rtl">', 1)
        s = s.replace("</head>", '<link rel="preload" as="image" href="image/landing-hero.webp" fetchpriority="high">\n'
                      '<link rel="preconnect" href="https://unpkg.com" crossorigin>\n</head>', 1)
    if name == "about":
        s = s.replace('class="st-hero" src="image/about-hero.webp" alt=""', 'class="st-hero" src="image/about-hero.webp" alt="الكابتن عاصم التميمي مدرب لياقة وتغذية"')
        s = s.replace('src="image/women-training.webp" alt=""', 'src="image/women-training.webp" alt="تمرين سيدات مع الكابتن عاصم التميمي"')
    s = re.sub(r'\s*<meta name="description"[^>]*>', "", s)
    s = re.sub(r'\s*<meta property="og:(?:title|type|description)"[^>]*>', "", s)
    if name in META:
        s = re.sub(r"<title[^>]*>.*?</title>", lambda m: re.sub(r">.*<", ">" + META[name]["title"] + "<", m.group(0)), s, count=1, flags=re.S)
    return s


def _jsonld(name, request, base):
    from .models import Package
    pkgs = list(Package.objects.filter(is_active=True, is_visible=True, price__isnull=False).order_by("sort_order", "weeks"))
    graph = []
    if name == "index":
        graph += [
            {"@type": "WebSite", "@id": base + "/#site", "url": base + "/", "name": NAME_AR, "alternateName": NAME_EN, "inLanguage": ["ar", "en"]},
            {"@type": "Person", "@id": base + "/#coach", "name": NAME_AR, "alternateName": NAME_EN,
             "jobTitle": "مدرب لياقة بدنية وأخصائي تغذية", "url": base + "/", "image": base + "/image/landing-hero.webp"},
            {"@type": "ProfessionalService", "name": f"{NAME_AR} — تدريب وتغذية أونلاين", "url": base + "/",
             "provider": {"@id": base + "/#coach"}, "areaServed": "Worldwide", "serviceType": "Online fitness coaching and nutrition plans"},
        ]
        for p in pkgs:
            graph.append(_product(p, base))
    elif name == "package":
        code = request.GET.get("pkg", "")
        weeks = request.GET.get("weeks", "")
        sel = [p for p in pkgs if p.code == code and str(p.weeks) == weeks] or [p for p in pkgs if p.code == code]
        for p in sel[:1]:
            graph.append(_product(p, base))
        graph.append({"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": NAME_AR, "item": base + "/"},
            {"@type": "ListItem", "position": 2, "name": "الباقات", "item": base + "/#packages"},
            {"@type": "ListItem", "position": 3, "name": sel[0].name if sel else "تفاصيل الباقة"}]})
    elif name == "about":
        graph.append({"@type": "AboutPage", "url": base + "/about.html", "name": META["about"]["title"], "about": {"@id": base + "/#coach"}})
    if not graph:
        return ""
    data = {"@context": "https://schema.org", "@graph": graph}
    return '<script type="application/ld+json">' + json.dumps(data, ensure_ascii=False).replace("</", "<\\/") + "</script>"


def _product(p, base):
    return {"@type": "Product", "name": p.name, "description": p.description or f"{p.name} — {p.weeks} أسبوع",
            "brand": {"@type": "Person", "name": NAME_AR},
            "offers": {"@type": "Offer", "price": str(p.price), "priceCurrency": p.currency, "availability": "https://schema.org/InStock",
                       "url": f"{base}/package.html?pkg={p.code}&weeks={p.weeks}"}}


def _head_extra(name, request, base):
    m = META.get(name)
    parts = ['<meta name="theme-color" content="#04f8fe">']
    if name in NOINDEX_PAGES:
        parts.append('<meta name="robots" content="noindex, nofollow">')
        return "\n".join(parts)
    parts.append('<meta name="robots" content="index, follow, max-image-preview:large">')
    if m:
        path = m["path"]
        if name == "package":
            code, weeks = request.GET.get("pkg", "gold"), request.GET.get("weeks", "12")
            if re.fullmatch(r"[a-z]{3,12}", code) and weeks in ("4", "12"):
                path += f"?pkg={code}&weeks={weeks}"
        url = base + path
        parts += [
            f'<meta name="description" content="{m["desc"]}">',
            f'<link rel="canonical" href="{url}">',
            '<meta property="og:type" content="website">', '<meta property="og:locale" content="ar_EG">',
            f'<meta property="og:site_name" content="{NAME_AR}">', f'<meta property="og:title" content="{m["title"]}">',
            f'<meta property="og:description" content="{m["desc"]}">', f'<meta property="og:url" content="{url}">',
            f'<meta property="og:image" content="{base}/image/landing-hero.webp">',
            '<meta name="twitter:card" content="summary_large_image">', f'<meta name="twitter:title" content="{m["title"]}">',
            f'<meta name="twitter:description" content="{m["desc"]}">', f'<meta name="twitter:image" content="{base}/image/landing-hero.webp">',
        ]
        parts.append(_jsonld(name, request, base))
    return "\n".join(x for x in parts if x)


def render(name, raw_loader, request):
    """raw_loader() -> (text, mtime_key). Returns the final HTML string."""
    text, key = raw_loader()
    ck = (name, key)
    if ck not in _cache:
        if len(_cache) > 40:
            _cache.clear()
        _cache[ck] = _static_part(name, text)
    html = _cache[ck]
    extra = _head_extra(name, request, site_url(request))
    return html.replace("</head>", extra + "\n</head>", 1)


class RobotsHeaderMiddleware:
    """X-Robots-Tag: noindex for admin, dashboard, API and private pages."""
    PREFIXES = ("/admin", "/dashboard", "/api/")
    EXACT = ("/form.html", "/form2.html", "/calc.html", "/pricing.html", "/payment-return.html")

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        r = self.get_response(request)
        p = request.path
        if p.startswith(self.PREFIXES) or p in self.EXACT:
            r["X-Robots-Tag"] = "noindex, nofollow"
        return r


def robots_txt(request):
    base = site_url(request)
    body = ("User-agent: *\nAllow: /\nDisallow: /admin/\nDisallow: /dashboard/\nDisallow: /api/\n"
            "Disallow: /form.html\nDisallow: /form2.html\nDisallow: /calc.html\nDisallow: /pricing.html\nDisallow: /payment-return.html\n\n"
            f"Sitemap: {base}/sitemap.xml\n")
    r = HttpResponse(body, content_type="text/plain; charset=utf-8")
    r["Cache-Control"] = "public, max-age=3600"
    return r


def sitemap_xml(request):
    from .models import Package
    base = site_url(request)
    urls = [("/", "1.0"), ("/about.html", "0.7")]
    for p in Package.objects.filter(is_active=True, is_visible=True).order_by("sort_order", "weeks"):
        urls.append((f"/package.html?pkg={p.code}&weeks={p.weeks}", "0.8"))
    items = "".join(f"<url><loc>{(base + u).replace('&', '&amp;')}</loc><priority>{pr}</priority></url>" for u, pr in urls)
    xml = f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{items}</urlset>'
    r = HttpResponse(xml, content_type="application/xml; charset=utf-8")
    r["Cache-Control"] = "public, max-age=3600"
    return r
