from django.contrib import admin

from .models import FormSubmission, Order, Package, WebhookEvent


@admin.register(Package)
class PackageAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "weeks", "price", "old_price", "currency", "is_active", "is_visible", "sort_order")
    list_editable = ("price", "old_price", "currency", "is_active", "is_visible", "sort_order")
    list_filter = ("code", "currency", "is_active", "is_visible")
    search_fields = ("name", "description")


class FormSubmissionInline(admin.StackedInline):
    model = FormSubmission
    extra = 0
    can_delete = False
    readonly_fields = ("pretty_data", "created_at", "updated_at")
    fields = ("pretty_data", "created_at", "updated_at")

    @admin.display(description="Client answers")
    def pretty_data(self, obj):
        from django.utils.html import format_html_join
        rows = ((k, v) for k, v in (obj.data or {}).items())
        return format_html_join("", "<div><b>{}:</b> {}</div>", rows)

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("public_id", "created_at", "customer_name", "customer_email", "customer_phone",
                    "package_name", "weeks", "amount", "currency", "status", "has_form")
    list_filter = ("status", "currency", "package_name", "created_at")
    search_fields = ("public_id", "customer_name", "customer_email", "customer_phone", "gateway_invoice_id")
    date_hierarchy = "created_at"
    inlines = [FormSubmissionInline]
    readonly_fields = [f.name for f in Order._meta.fields]

    @admin.display(boolean=True, description="Form")
    def has_form(self, obj):
        return hasattr(obj, "submission")

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(WebhookEvent)
class WebhookEventAdmin(admin.ModelAdmin):
    list_display = ("received_at", "event_type", "event_key", "order", "signature_valid", "processed", "note")
    list_filter = ("event_type", "signature_valid", "processed")
    readonly_fields = [f.name for f in WebhookEvent._meta.fields]

    def has_add_permission(self, request):
        return False
