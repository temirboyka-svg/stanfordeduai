import html

from django import template
from django.utils.html import mark_safe, strip_tags

from main.services.assignment_editor import sanitize_assignment_html


register = template.Library()


@register.filter
def assignment_rich_text(value):
    return mark_safe(sanitize_assignment_html(value))


@register.filter
def assignment_rich_text_preview(value, limit=120):
    try:
        limit = max(0, int(limit))
    except (TypeError, ValueError):
        limit = 120
    text = html.unescape(strip_tags(sanitize_assignment_html(value)))
    if len(text) <= limit:
        return text
    if limit <= 3:
        return "." * limit
    return text[:limit - 3].rstrip() + "..."
