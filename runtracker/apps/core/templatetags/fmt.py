from django import template

register = template.Library()


@register.filter
def km(meters):
    try:
        return f"{float(meters) / 1000:.2f}"
    except (TypeError, ValueError):
        return "0.00"


@register.filter
def hms(seconds):
    try:
        s = int(seconds)
    except (TypeError, ValueError):
        return "0:00"
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    return f"{h}:{m:02d}:{sec:02d}" if h else f"{m}:{sec:02d}"


@register.filter
def pace(sec_per_km):
    try:
        s = float(sec_per_km)
    except (TypeError, ValueError):
        return "--"
    if s <= 0:
        return "--"
    total = int(round(s))
    return f"{total // 60}:{total % 60:02d}"


@register.filter
def kmh(mps):
    try:
        return f"{float(mps) * 3.6:.1f}"
    except (TypeError, ValueError):
        return "0.0"
