"""All dashboard numbers. Revenue only counts PAID orders and is never mixed across currencies."""
from collections import defaultdict
from datetime import datetime, time, timedelta

from django.db.models import Count, Sum
from django.db.models.functions import TruncDate
from django.utils import timezone

from payments.models import FormSubmission, Order

from .models import Visit

RANGES = {1: "اليوم", 7: "٧ أيام", 30: "٣٠ يوم", 90: "٩٠ يوم", 365: "سنة"}
PAGE_LABELS = {
    "index.html": "الرئيسية", "about.html": "قصتي", "package.html": "تفاصيل الباقة", "form.html": "الفورم (بعد الدفع)",
    "form2.html": "فورم المتابعة", "calc.html": "حاسبة الأكل", "pricing.html": "الأسعار (قديمة)",
    "payment-return.html": "تأكيد الدفع",
}
DEVICE_LABELS = {"mobile": "موبايل", "tablet": "تابلت", "desktop": "كمبيوتر", "": "غير معروف"}
STATUS_LABELS = {"PAID": "مدفوع", "PENDING": "معلّق", "FAILED": "فشل", "CANCELLED": "ملغي"}


def window(days):
    today = timezone.localdate()
    start = timezone.make_aware(datetime.combine(today - timedelta(days=days - 1), time.min))
    end = timezone.now()
    return start, end, start - timedelta(days=days)


def _visits(s, e):
    return Visit.objects.filter(created_at__gte=s, created_at__lt=e)


def _totals(s, e):
    v = _visits(s, e)
    paid = Order.objects.filter(status=Order.Status.PAID, paid_at__gte=s, paid_at__lt=e)
    rev = {r["currency"]: r["t"] for r in paid.values("currency").annotate(t=Sum("amount"))}
    visitors = v.values("visitor_id").distinct().count()
    return {
        "visitors": visitors,
        "pageviews": v.count(),
        "orders": Order.objects.filter(created_at__gte=s, created_at__lt=e).count(),
        "paid": paid.count(),
        "revenue": rev,
    }


def _delta(cur, prev):
    if not prev:
        return None if not cur else 100.0
    return round((cur - prev) * 100.0 / prev, 1)


def _daterange(start, days):
    d0 = timezone.localtime(start).date()
    return [d0 + timedelta(days=i) for i in range(days)]


def _label(value, mapping, empty="مباشر"):
    return mapping.get(value, value) if value else empty


def _with_pct(items, key):
    m = max([i[key] for i in items] or [1]) or 1
    for i in items:
        i["pct"] = round(i[key] * 100.0 / m, 1)
    return items


def overview(days):
    s, e, ps = window(days)
    cur, prev = _totals(s, e), _totals(ps, s)
    conv = round(cur["paid"] * 100.0 / cur["visitors"], 2) if cur["visitors"] else 0.0
    prev_conv = round(prev["paid"] * 100.0 / prev["visitors"], 2) if prev["visitors"] else 0.0

    revenue_cards = []
    for cur_code in sorted(set(cur["revenue"]) | set(prev["revenue"]) | {"EGP"}):
        c, p = cur["revenue"].get(cur_code, 0), prev["revenue"].get(cur_code, 0)
        revenue_cards.append({"currency": cur_code, "value": c, "delta": _delta(float(c), float(p))})

    # ---- daily series
    dates = _daterange(s, days)
    vis_by_day = {r["d"]: r for r in _visits(s, e).annotate(d=TruncDate("created_at"))
                  .values("d").annotate(u=Count("visitor_id", distinct=True), p=Count("id"))}
    ord_by_day = {r["d"]: r["c"] for r in Order.objects.filter(created_at__gte=s, created_at__lt=e)
                  .annotate(d=TruncDate("created_at")).values("d").annotate(c=Count("id"))}
    paid_by_day = {r["d"]: r["c"] for r in Order.objects.filter(status="PAID", paid_at__gte=s, paid_at__lt=e)
                   .annotate(d=TruncDate("paid_at")).values("d").annotate(c=Count("id"))}
    rev_rows = (Order.objects.filter(status="PAID", paid_at__gte=s, paid_at__lt=e)
                .annotate(d=TruncDate("paid_at")).values("d", "currency").annotate(t=Sum("amount")))
    rev_by = defaultdict(dict)
    for r in rev_rows:
        rev_by[r["currency"]][r["d"]] = float(r["t"])
    series = {
        "labels": [d.strftime("%d/%m") for d in dates],
        "visitors": [vis_by_day.get(d, {}).get("u", 0) for d in dates],
        "pageviews": [vis_by_day.get(d, {}).get("p", 0) for d in dates],
        "orders": [ord_by_day.get(d, 0) for d in dates],
        "paid": [paid_by_day.get(d, 0) for d in dates],
        "revenue": [{"currency": c, "data": [rev_by[c].get(d, 0) for d in dates]} for c in sorted(rev_by)],
    }

    # ---- breakdowns
    v = _visits(s, e)

    def top(field, mapping=None, empty="مباشر", limit=8):
        rows = (v.values(field).annotate(c=Count("id"), u=Count("visitor_id", distinct=True)).order_by("-c")[:limit])
        out = [{"label": _label(r[field], mapping or {}, empty), "views": r["c"], "visitors": r["u"]} for r in rows]
        return _with_pct(out, "views")

    pages = top("path", PAGE_LABELS)
    referrers = top("referrer", empty="مباشر / غير معروف")
    for r in referrers:
        r["label"] = r["label"].replace("utm:", "حملة: ")
    devices = top("device", DEVICE_LABELS, "غير معروف", 5)
    browsers = top("browser", None, "غير معروف", 6)
    countries = top("country", None, "غير معروف", 8)

    viewed = (v.filter(path="package.html").exclude(detail="").values("detail").annotate(c=Count("id")).order_by("-c")[:6])
    sold = (Order.objects.filter(status="PAID", paid_at__gte=s, paid_at__lt=e)
            .values("package_name", "weeks", "currency").annotate(c=Count("id"), t=Sum("amount")).order_by("-c"))
    packages_sold = _with_pct([{"label": f'{r["package_name"]} ({r["weeks"]}w)', "count": r["c"], "revenue": r["t"], "currency": r["currency"]} for r in sold], "count")

    # ---- funnel (unique visitors -> package page -> checkout started -> paid -> form submitted)
    funnel = [
        ("زوّار", cur["visitors"]),
        ("شافوا صفحة باقة", v.filter(path="package.html").values("visitor_id").distinct().count()),
        ("بدأوا الدفع", cur["orders"]),
        ("دفعوا", Order.objects.filter(status="PAID", created_at__gte=s, created_at__lt=e).count()),
        ("ملوا الفورم", FormSubmission.objects.filter(order__created_at__gte=s, order__created_at__lt=e).count()),
    ]
    top_count = max(funnel[0][1], 1)
    funnel = [{"label": l, "value": n, "pct": round(n * 100.0 / top_count, 1)} for l, n in funnel]

    live = Visit.objects.filter(created_at__gte=timezone.now() - timedelta(minutes=5)).values("visitor_id").distinct().count()
    statuses = {r["status"]: r["c"] for r in Order.objects.filter(created_at__gte=s, created_at__lt=e).values("status").annotate(c=Count("id"))}

    return {
        "days": days, "ranges": RANGES, "live": live,
        "kpi": {
            "visitors": {"value": cur["visitors"], "delta": _delta(cur["visitors"], prev["visitors"])},
            "pageviews": {"value": cur["pageviews"], "delta": _delta(cur["pageviews"], prev["pageviews"])},
            "orders": {"value": cur["orders"], "delta": _delta(cur["orders"], prev["orders"])},
            "paid": {"value": cur["paid"], "delta": _delta(cur["paid"], prev["paid"])},
            "conversion": {"value": conv, "delta": _delta(conv, prev_conv)},
        },
        "revenue_cards": revenue_cards,
        "series": series, "pages": pages, "referrers": referrers, "devices": devices, "browsers": browsers,
        "countries": countries, "packages_sold": packages_sold,
        "packages_viewed": _with_pct([{"label": r["detail"], "views": r["c"]} for r in viewed], "views"),
        "funnel": funnel,
        "status_counts": [{"key": k, "label": STATUS_LABELS[k], "count": statuses.get(k, 0)} for k in STATUS_LABELS],
        "recent_orders": Order.objects.select_related("package").order_by("-created_at")[:8],
        "has_visits": Visit.objects.exists(),
    }


def wa_number(phone):
    d = "".join(ch for ch in phone if ch.isdigit())
    if d.startswith("00"):
        d = d[2:]
    elif d.startswith("0"):
        d = "20" + d[1:]
    return d
