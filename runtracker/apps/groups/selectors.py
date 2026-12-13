from datetime import datetime, time

from django.db.models import Count, Sum
from django.http import Http404
from django.utils import timezone

from apps.core.dates import period_bounds

from .models import GroupCompetition, GroupMembership, RunningGroup


def groups_for(user):
    return RunningGroup.objects.filter(
        memberships__user=user, memberships__status=GroupMembership.ACTIVE).distinct().order_by("name")


def get_group_for_member(user, group_id):
    """404 (not 403) for non-members so group existence is never leaked."""
    try:
        group = RunningGroup.objects.get(pk=group_id)
    except RunningGroup.DoesNotExist:
        raise Http404
    m = GroupMembership.objects.filter(group=group, user=user, status=GroupMembership.ACTIVE).first()
    if not m:
        raise Http404
    return group, m


def get_group_for_admin(user, group_id):
    group, m = get_group_for_member(user, group_id)
    if m.role != GroupMembership.ADMIN:
        raise Http404
    return group, m


def active_members(group):
    return GroupMembership.objects.filter(group=group, status=GroupMembership.ACTIVE).select_related("user", "user__profile")


def leaderboard(group, start, end, metric="distance"):
    """Counts only completed activities the owner shared WITH THIS GROUP."""
    from apps.running.models import RunningActivity

    members = list(active_members(group))
    rows = (RunningActivity.objects.filter(
        group=group, visibility=RunningActivity.VIS_GROUP, status=RunningActivity.COMPLETED,
        started_at__gte=start, started_at__lt=end, user__in=[m.user_id for m in members])
        .values("user_id").annotate(dist=Sum("distance_meters"), secs=Sum("duration_seconds"), runs=Count("id")))
    by_user = {r["user_id"]: r for r in rows}
    out = []
    for m in members:
        r = by_user.get(m.user_id, {})
        dist, secs, runs = r.get("dist") or 0, r.get("secs") or 0, r.get("runs") or 0
        out.append({
            "user": m.user, "distance_m": dist, "duration_s": secs, "runs": runs,
            "pace": (secs / (dist / 1000)) if dist else 0,
        })
    key = {"distance": "distance_m", "time": "duration_s", "runs": "runs"}.get(metric, "distance_m")
    out.sort(key=lambda r: r[key], reverse=True)
    for i, r in enumerate(out, 1):
        r["rank"] = i
    return out


def competition_bounds(c: GroupCompetition):
    tz = timezone.get_current_timezone()
    start = timezone.make_aware(datetime.combine(c.starts_on, time.min), tz)
    end = timezone.make_aware(datetime.combine(c.ends_on, time.max), tz)
    return start, end


def group_stats(group):
    from apps.running.models import RunningActivity

    qs = RunningActivity.objects.filter(group=group, visibility="group", status="completed")
    a = qs.aggregate(dist=Sum("distance_meters"), secs=Sum("duration_seconds"), runs=Count("id"))
    return {"distance_m": a["dist"] or 0, "duration_s": a["secs"] or 0, "runs": a["runs"] or 0,
            "members": active_members(group).count()}


def board_for_period(group, period):
    start, end = period_bounds(period)
    return start, end, leaderboard(group, start, end)
