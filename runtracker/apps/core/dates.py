from datetime import timedelta

from django.utils import timezone


def period_bounds(period: str, now=None):
    """Return (start, end) aware datetimes in the current timezone for the
    current week (Mon-Sun) or month."""
    now = timezone.localtime(now or timezone.now())
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
    if period == "monthly":
        start = midnight.replace(day=1)
        nxt = (start + timedelta(days=32)).replace(day=1)
        return start, nxt
    start = midnight - timedelta(days=midnight.weekday())
    return start, start + timedelta(days=7)
