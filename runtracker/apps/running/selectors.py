"""READ access. `visible_activities_for` is the ONLY sanctioned way to query
activities that may belong to someone else. Never use RunningActivity.objects
directly in views for cross-user data."""
from django.conf import settings
from django.db.models import Exists, OuterRef, Q
from django.http import Http404
from django.shortcuts import get_object_or_404

from apps.core.geo import trim_privacy_zone
from apps.groups.models import GroupMembership

from .models import RunningActivity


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
    return get_object_or_404(visible_activities_for(user).select_related("user", "user__profile", "group"), pk=pk)


def get_own_activity(user, pk):
    """Owner-only access (writes, deletes). 404 for everyone else."""
    return get_object_or_404(RunningActivity.objects.select_related("user", "user__profile"), pk=pk, user=user)


def user_history(user, date_from=None, date_to=None):
    qs = RunningActivity.objects.filter(user=user, status=RunningActivity.COMPLETED)
    if date_from:
        qs = qs.filter(started_at__date__gte=date_from)
    if date_to:
        qs = qs.filter(started_at__date__lte=date_to)
    return qs


def active_activity(user):
    return RunningActivity.objects.filter(user=user, status__in=RunningActivity.ACTIVE_STATUSES).first()


def route_segments(activity, viewer):
    """Return the route as a list of segments [[ [lat,lng], ... ], ...].
    Non-owners get the owner's privacy zone trimmed from start and end."""
    from apps.core.geo import TrackPoint, process_track

    rows = activity.points.order_by("seq").values_list(
        "seq", "segment", "latitude", "longitude", "accuracy", "recorded_at")
    pts = [TrackPoint(s, seg, la, lo, acc, t.timestamp()) for s, seg, la, lo, acc, t in rows]
    result = process_track(pts, settings.GPS_MAX_ACCURACY_M, settings.GPS_MAX_SPEED_MPS, settings.GPS_MIN_MOVE_M)
    flat = [(p.lat, p.lon, p.segment) for p in result.accepted]
    if viewer.pk != activity.user_id:
        profile = activity.user.profile
        if profile.hide_start_end and profile.privacy_zone_meters:
            flat = trim_privacy_zone(flat, profile.privacy_zone_meters)
    segs, current, cur_seg = [], [], None
    for la, lo, sg in flat:
        if cur_seg is not None and sg != cur_seg and current:
            segs.append(current)
            current = []
        cur_seg = sg
        current.append([la, lo])
    if current:
        segs.append(current)
    return segs
