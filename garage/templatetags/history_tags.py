import re

from django import template
from django.utils.html import escape, format_html
from django.utils.safestring import mark_safe

register = template.Library()


@register.filter
def highlight(text, query):
    """Escape `text` and wrap each case-insensitive match of `query` in <mark>."""
    text = "" if text is None else str(text)
    if not query:
        return escape(text)
    pieces, last = [], 0
    for match in re.finditer(re.escape(query), text, flags=re.IGNORECASE):
        pieces.append(escape(text[last : match.start()]))
        pieces.append(format_html('<mark class="bg-warning/50 rounded-sm">{}</mark>', match[0]))
        last = match.end()
    pieces.append(escape(text[last:]))
    return mark_safe("".join(pieces))


@register.filter
def thousands(number):
    """84210 -> 84,210."""
    return f"{number:,}"


@register.simple_tag
def page_url(filters, number):
    return filters.url(page=number)


@register.simple_tag
def kind_url(filters, kind):
    return filters.url(kind=kind)
