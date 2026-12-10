import csv

from django.contrib.admin.views.decorators import staff_member_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import Http404, HttpResponse
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.cache import never_cache

from payments.models import Order, Package

from . import stats

PAGE_SIZE = 25


def _days(request):
    try:
        d = int(request.GET.get("range", 30))
    except ValueError:
        d = 30
    return d if d in stats.RANGES else 30


@staff_member_required
@never_cache
def overview(request):
    ctx = stats.overview(_days(request))
    ctx["nav"] = "overview"
    return render(request, "dashboard/overview.html", ctx)


def _csv_safe(v):
    s = "" if v is None else str(v)
    return "'" + s if s[:1] in ("=", "+", "-", "@", "\t", "\r") else s   # spreadsheet formula injection


def _orders_qs(request):
    qs = Order.objects.select_related("package", "submission").order_by("-created_at")
    status = request.GET.get("status", "").upper()
    if status in stats.STATUS_LABELS:
        qs = qs.filter(status=status)
    pkg = request.GET.get("package", "")
    if pkg:
        qs = qs.filter(package__code=pkg)
    q = request.GET.get("q", "").strip()
    if q:
        qs = qs.filter(Q(customer_name__icontains=q) | Q(customer_email__icontains=q) |
                       Q(customer_phone__icontains=q) | Q(gateway_invoice_id__icontains=q) | Q(public_id__startswith=q))
    return qs, status, pkg, q


@staff_member_required
@never_cache
def orders(request):
    qs, status, pkg, q = _orders_qs(request)
    if request.GET.get("export") == "csv":
        resp = HttpResponse(content_type="text/csv; charset=utf-8")
        resp["Content-Disposition"] = 'attachment; filename="orders.csv"'
        resp.write("﻿")
        w = csv.writer(resp)
        w.writerow(["Order", "Created", "Status", "Name", "Email", "Phone", "Package", "Weeks", "Amount", "Currency", "Paid at", "Form submitted"])
        for o in qs:
            w.writerow([_csv_safe(x) for x in (
                o.public_id, timezone.localtime(o.created_at).strftime("%Y-%m-%d %H:%M"), o.status, o.customer_name,
                o.customer_email, o.customer_phone, o.package_name, o.weeks, o.amount, o.currency,
                timezone.localtime(o.paid_at).strftime("%Y-%m-%d %H:%M") if o.paid_at else "",
                "yes" if hasattr(o, "submission") else "no")])
        return resp
    page = Paginator(qs, PAGE_SIZE).get_page(request.GET.get("page"))
    rows = [{"o": o, "wa": stats.wa_number(o.customer_phone), "has_form": hasattr(o, "submission")} for o in page]
    keep = "&".join(f"{k}={v}" for k, v in (("status", status), ("package", pkg), ("q", q)) if v)
    return render(request, "dashboard/orders.html", {
        "nav": "orders", "page": page, "rows": rows, "status": status, "package": pkg, "q": q, "keep": keep,
        "statuses": stats.STATUS_LABELS, "package_codes": Package.CODE_CHOICES,
    })


@staff_member_required
@never_cache
def order_detail(request, order_id):
    try:
        o = Order.objects.select_related("package", "submission").get(public_id=order_id)
    except Order.DoesNotExist:
        raise Http404
    sub = getattr(o, "submission", None)
    return render(request, "dashboard/order_detail.html", {
        "nav": "orders", "o": o, "wa": stats.wa_number(o.customer_phone), "sub": sub,
        "answers": [(k, "، ".join(map(str, v)) if isinstance(v, list) else v) for k, v in (sub.data or {}).items()] if sub else [],
        "events": o.webhook_events.all(), "status_label": stats.STATUS_LABELS.get(o.status, o.status),
    })
