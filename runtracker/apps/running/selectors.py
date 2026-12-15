"""READ access. `visible_activities_for` is the ONLY sanctioned way to query
activities that may belong to someone else. Never use RunningActivity.objects
directly in views for cross-user data."""
from calendar import monthrange
from datetime import datetime, timedelta

from django.conf import settings
from django.db.models import Count, Exists, OuterRef, Q, Sum
from django.db.models.functions import Coalesce, TruncDate
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.utils import timezone

from apps.core.geo import trim_privacy_zone
from apps.groups.models import GroupMembership

from .models import RunningActivity, RunningGear


def visible_activities_for(user):
    viewer_member = GroupMembership.objects.filter(
        group=OuterRef("group"), user=user, status=GroupMembership.ACTIVE)
    owner_member = GroupMembership.objects.filter(
        group=OuterRef("group"), user=OuterRef("user"), status=GroupMembership.ACTIVE)
    shared = (Q(visibility=RunningActivity.VIS_GROUP, status=RunningActivity.COMPLETED, group__isnull=False)
              & Exists(viewer_member) & Exists(owner_member))
    q = Q(user=user) | shared
    if settings.ALLOW_PUBLIC_ACTIVITIES:
        q |= Q(visibility=RunningActivity.VIS_PUBLIC, status=RunningActivity.COMPLETED)
    return RunningActivity.objects.filter(q)


def get_visible_activity(user, pk):
    return get_object_or_404(
        visible_activities_for(user).select_related("user", "user__profile", "group", "gear"), pk=pk,
    )


def get_own_activity(user, pk):
    """Owner-only access (writes, deletes). 404 for everyone else."""
    return get_object_or_404(
        RunningActivity.objects.select_related("user", "user__profile", "gear"), pk=pk, user=user,
    )


def user_history(user, date_from=None, date_to=None):
    qs = RunningActivity.objects.filter(user=user, status=RunningActivity.COMPLETED)
    if date_from:
        qs = qs.filter(started_at__date__gte=date_from)
    if date_to:
        qs = qs.filter(started_at__date__lte=date_to)
    return qs


def history_calendar(user, month=None):
    current_month = timezone.localdate().replace(day=1)
    month = month or current_month
    next_month = (month.replace(day=28) + timedelta(days=4)).replace(day=1)
    current_timezone = timezone.get_current_timezone()
    start = timezone.make_aware(datetime.combine(month, datetime.min.time()), current_timezone)
    end = timezone.make_aware(datetime.combine(next_month, datetime.min.time()), current_timezone)
    rows = (user_history(user).filter(started_at__gte=start, started_at__lt=end)
            .annotate(day=TruncDate("started_at", tzinfo=current_timezone))
            .values("day").annotate(distance_m=Sum("distance_meters"), runs=Count("id")))
    activity_by_day = {row["day"]: row for row in rows}

    cells = [None] * month.weekday()
    total_m = 0
    run_count = 0
    for day_number in range(1, monthrange(month.year, month.month)[1] + 1):
        day = month.replace(day=day_number)
        activity = activity_by_day.get(day, {})
        distance_m = activity.get("distance_m") or 0
        count = activity.get("runs") or 0
        total_m += distance_m
        run_count += count
        cells.append({
            "date": day,
            "distance_km": round(distance_m / 1000, 1),
            "run_count": count,
            "is_today": day == timezone.localdate(),
        })
    cells.extend([None] * ((7 - len(cells) % 7) % 7))
    weeks = [cells[index:index + 7] for index in range(0, len(cells), 7)]

    previous_month = (month.replace(day=1) - timedelta(days=1)).replace(day=1)
    return {
        "month": month,
        "month_key": month.strftime("%Y-%m"),
        "label": month.strftime("%B %Y"),
        "previous_month": previous_month.strftime("%Y-%m"),
        "next_month": next_month.strftime("%Y-%m") if month < current_month else None,
        "weekdays": ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"),
        "weeks": weeks,
        "total_km": round(total_m / 1000, 1),
        "run_count": run_count,
    }


def gear_for(user):
    gear_items = list(
        RunningGear.objects.filter(user=user)
        .annotate(distance_m=Coalesce(
            Sum("runs__distance_meters", filter=Q(runs__status=RunningActivity.COMPLETED)), 0.0,
        ))
        .order_by("is_retired", "name")
    )
    for gear in gear_items:
        if gear.gear_type == RunningGear.SHOES:
            target_m = (gear.target_distance_km or 700) * 1000
            gear.distance_km = round(gear.distance_m / 1000, 1)
            gear.remaining_km = round(max(0, target_m - gear.distance_m) / 1000, 1)
            gear.wear_percent = min(100, round(gear.distance_m * 100 / target_m))
    return gear_items


def active_activity(user):
    return RunningActivity.objects.filter(user=user, status__in=RunningActivity.ACTIVE_STATUSES).first()


def route_segments(activity, viewer):
    return route_data(activity, viewer)["segments"]


def route_data(activity, viewer):
    """Return the route as a list of segments [[ [lat,lng], ... ], ...].
    Non-owners get the owner's privacy zone trimmed from start and end."""
    from apps.core.geo import TrackPoint, haversine_m, process_track

    rows = activity.points.order_by("seq").values_list(
        "seq", "segment", "latitude", "longitude", "accuracy", "recorded_at")
    pts = [TrackPoint(s, seg, la, lo, acc, t.timestamp()) for s, seg, la, lo, acc, t in rows]
    result = process_track(pts, settings.GPS_MAX_ACCURACY_M, settings.GPS_MAX_SPEED_MPS, settings.GPS_MIN_MOVE_M)
    flat = [(p.lat, p.lon, p.segment, p) for p in result.accepted]
    if viewer.pk != activity.user_id:
        profile = activity.user.profile
        if profile.hide_start_end and profile.privacy_zone_meters:
            flat = trim_privacy_zone(flat, profile.privacy_zone_meters)
    segs, current, cur_seg = [], [], None
    visible_points = {id(point) for _, _, _, point in flat}
    for la, lo, sg, point in flat:
        if cur_seg is not None and sg != cur_seg and current:
            segs.append(current)
            current = []
        cur_seg = sg
        current.append([la, lo])
    if current:
        segs.append(current)

    fastest_point, fastest_speed, previous = None, 0.0, None
    for point in result.accepted:
        if (previous is not None and previous.segment == point.segment
                and id(previous) in visible_points and id(point) in visible_points):
            dt = point.t - previous.t
            if dt > 0:
                speed = haversine_m(previous.lat, previous.lon, point.lat, point.lon) / dt
                if speed > fastest_speed:
                    fastest_speed, fastest_point = speed, point
        previous = point
    fastest = None
    if fastest_point is not None:
        fastest = {
            "lat": fastest_point.lat,
            "lon": fastest_point.lon,
            "speed_mps": fastest_speed,
            "recorded_at": fastest_point.t,
        }
    return {"segments": segs, "fastest_point": fastest}
