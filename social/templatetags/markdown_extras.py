import markdown
from django import template
from django.utils.safestring import mark_safe

register = template.Library()


@register.filter(name="commonmark")
def commonmark(value):
    """
    Render a CommonMark (Markdown) string as HTML.

    Usage in templates:
        {{ entry.content|commonmark }}
    """
    if not value:
        return ""
    return mark_safe(markdown.markdown(value, extensions=["extra", "sane_lists"]))
