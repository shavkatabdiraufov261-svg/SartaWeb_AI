from django import template

register = template.Library()


@register.filter
def stars(value):
    """4.6 -> ★★★★★, 3.2 -> ★★★☆☆"""
    try:
        n = max(0, min(5, int(round(float(value)))))
    except (TypeError, ValueError):
        n = 0
    return '★' * n + '☆' * (5 - n)
