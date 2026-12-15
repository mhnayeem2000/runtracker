from datetime import datetime, timedelta

from django.db.models import Avg, Count, Max, Sum
from django.db.models.functions import TruncDate, TruncMonth, TruncWeek
from django.utils import timezone

from apps.running.models import RunningActivity


def _completed(user):
    return RunningActivity.objects.filter(user=user, status=RunningActivity.COMPLETED)


def summary(user):
    qs = _completed(user)
    a = qs.aggregate(dist=Sum("distance_meters"), secs=Sum("duration_seconds"), runs=Count("id"),
                     avg_speed=Avg("average_speed"), top=Max("max_speed"))
    dist, secs = a["dist"] or 0, a["secs"] or 0
    return {
        "distance_m": dist, "duration_s": secs, "runs": a["runs"] or 0,
        "avg_pace": (secs / (dist / 1000)) if dist > 0 else 0,
        "avg_speed": (dist / secs) if secs > 0 else 0,
        "max_speed": a["top"] or 0,
    }


def personal_records(user):
    qs = _completed(user)
    longest = qs.order_by("-distance_meters").first()
    longest_time = qs.order_by("-duration_seconds").first()
    # Fastest pace among runs of at least 1 km (shorter runs make pace meaningless)
    fastest = qs.filter(distance_meters__gte=1000, average_pace__gt=0).order_by("average_pace").first()
    top_speed = qs.order_by("-max_speed").first()
    return {"longest": longest, "longest_time": longest_time, "fastest": fastest, "top_speed": top_speed}


def weekly_series(user, weeks=8):
    now = timezone.localtime()
    start = (now - timedelta(days=now.weekday() + 7 * (weeks - 1))).replace(hour=0, minute=0, second=0, microsecond=0)
    rows = (_completed(user).filter(started_at__gte=start).annotate(b=TruncWeek("started_at"))
            .values("b").annotate(d=Sum("distance_meters")))
    got = {timezone.localtime(r["b"]).date(): r["d"] for r in rows}
    labels, values = [], []
    for i in range(weeks):
        day = (start + timedelta(weeks=i)).date()
        labels.append(day.strftime("%d %b"))
        values.append(round((got.get(day, 0) or 0) / 1000, 2))
    return {"labels": labels, "values": values}


def monthly_series(user, months=12):
    now = timezone.localtime()
    y, m = now.year, now.month
    keys = []
    for _ in range(months):
        keys.append((y, m))
        m -= 1
        if m == 0:
            y, m = y - 1, 12
    keys.reverse()
    start = timezone.make_aware(datetime(keys[0][0], keys[0][1], 1))
    rows = (_completed(user).filter(started_at__gte=start).annotate(b=TruncMonth("started_at"))
            .values("b").annotate(d=Sum("distance_meters")))
    got = {(timezone.localtime(r["b"]).year, timezone.localtime(r["b"]).month): r["d"] for r in rows}
    labels = [datetime(y, m, 1).strftime("%b %y") for y, m in keys]
    return {"labels": labels, "values": [round((got.get(k, 0) or 0) / 1000, 2) for k in keys]}


def weekly_goal_progress(user):
    now = timezone.localtime()
    week_start = now.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=now.weekday())
    week_end = week_start + timedelta(days=7)
    distance_m = (_completed(user).filter(started_at__gte=week_start, started_at__lt=week_end)
                  .aggregate(total=Sum("distance_meters"))["total"] or 0)
    target_km = user.profile.weekly_goal_km
    target_m = target_km * 1000
    completed = distance_m >= target_m
    return {
        "distance_km": round(distance_m / 1000, 1),
        "target_km": target_km,
        "remaining_km": round(max(0, target_m - distance_m) / 1000, 1),
        "progress_percent": min(100, round(distance_m * 100 / target_m)),
        "completed": completed,
        "week_start": week_start.date(),
        "week_end": (week_end - timedelta(days=1)).date(),
    }


def running_streak(user):
    today = timezone.localdate()
    run_days = sorted({
        day for day in _completed(user)
        .annotate(local_day=TruncDate("started_at", tzinfo=timezone.get_current_timezone()))
        .values_list("local_day", flat=True)
        .distinct()
        if day <= today
    })
    run_day_set = set(run_days)

    current_days = 0
    streak_day = today if today in run_day_set else today - timedelta(days=1)
    while streak_day in run_day_set:
        current_days += 1
        streak_day -= timedelta(days=1)

    longest_days = 0
    consecutive_days = 0
    previous_day = None
    for day in run_days:
        consecutive_days = consecutive_days + 1 if previous_day == day - timedelta(days=1) else 1
        longest_days = max(longest_days, consecutive_days)
        previous_day = day

    return {
        "current_days": current_days,
        "longest_days": longest_days,
        "ran_today": today in run_day_set,
    }


def platform_stats():
    from django.contrib.auth import get_user_model

    from apps.groups.models import RunningGroup

    U = get_user_model()
    a = RunningActivity.objects.filter(status=RunningActivity.COMPLETED).aggregate(
        dist=Sum("distance_meters"), runs=Count("id"))
    return {"users": U.objects.count(), "active_users": U.objects.filter(is_active=True).count(),
            "groups": RunningGroup.objects.count(), "runs": a["runs"] or 0,
            "distance_km": round((a["dist"] or 0) / 1000, 1)}
