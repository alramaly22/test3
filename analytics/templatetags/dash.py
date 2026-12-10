from django import template

from analytics.stats import STATUS_LABELS

register = template.Library()


@register.filter
def ar_status(value):
    return STATUS_LABELS.get(value, value)
