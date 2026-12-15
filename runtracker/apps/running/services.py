from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.core import polyline
from apps.core.geo import TrackPoint, process_track

from .models import RunningActivity, RunningGear


class ActiveActivityExists(ValidationError):
    pass


def _check_group(user, group):
    from apps.groups.models import GroupMembership

    if group is None:
        return
    if not GroupMembership.objects.filter(group=group, user=user, status=GroupMembership.ACTIVE).exists():
        raise PermissionDenied("You are not an active member of that group.")


def start_activity(user, title="Run", visibility=RunningActivity.VIS_PRIVATE, group=None):
    _check_group(user, group)
    if visibility == RunningActivity.VIS_GROUP and group is None:
        raise ValidationError("Choose a group to share with.")
    if visibility == RunningActivity.VIS_PUBLIC and not settings.ALLOW_PUBLIC_ACTIVITIES:
        raise ValidationError("Public sharing is not enabled.")
    try:
        with transaction.atomic():
            return RunningActivity.objects.create(
                user=user, title=(title or "Run")[:120], visibility=visibility, group=group,
                started_at=timezone.now())
    except IntegrityError:
        raise ActiveActivityExists("You already have an active run. Finish or discard it first.")


def pause_activity(activity):
    if activity.status != RunningActivity.RECORDING:
        raise ValidationError("Only a recording run can be paused.")
    activity.status = RunningActivity.PAUSED
    activity.save(update_fields=["status"])
    return activity


def resume_activity(activity):
    if activity.status != RunningActivity.PAUSED:
        raise ValidationError("Only a paused run can be resumed.")
    activity.status = RunningActivity.RECORDING
    activity.current_segment += 1
    activity.save(update_fields=["status", "current_segment"])
    return activity


def recompute_stats(activity):
    """Server-authoritative stats from stored points. Clients never submit totals."""
    rows = activity.points.order_by("seq").values_list(
        "seq", "segment", "latitude", "longitude", "accuracy", "recorded_at")
    pts = [TrackPoint(s, seg, la, lo, acc, t.timestamp()) for s, seg, la, lo, acc, t in rows]
    r = process_track(pts, settings.GPS_MAX_ACCURACY_M, settings.GPS_MAX_SPEED_MPS, settings.GPS_MIN_MOVE_M)
    activity.distance_meters = round(r.distance_m, 1)
    activity.duration_seconds = r.duration_s
    activity.average_speed = round(r.avg_speed, 3)
    activity.max_speed = round(r.max_speed, 3)
    activity.average_pace = round(r.avg_pace, 1)
    activity.route_polyline = polyline.encode([(p.lat, p.lon) for p in r.accepted]) if r.accepted else ""
    if r.accepted:
        last_t = r.accepted[-1].t
        from datetime import datetime, timezone as dtz
        activity.ended_at = datetime.fromtimestamp(last_t, tz=dtz.utc)
    activity.save(update_fields=["distance_meters", "duration_seconds", "average_speed", "max_speed",
                                 "average_pace", "route_polyline", "ended_at"])
    return activity


@transaction.atomic
def finish_activity(activity):
    from apps.achievements.services import evaluate_achievements

    if activity.status == RunningActivity.DISCARDED:
        raise ValidationError("This run was discarded.")
    if activity.status != RunningActivity.COMPLETED:
        activity.status = RunningActivity.COMPLETED
        activity.ended_at = timezone.now()
        activity.save(update_fields=["status", "ended_at"])
    recompute_stats(activity)
    if activity.ended_at is None:
        activity.ended_at = timezone.now()
        activity.save(update_fields=["ended_at"])
    evaluate_achievements(activity.user)
    return activity


def discard_activity(activity):
    activity.status = RunningActivity.DISCARDED
    activity.save(update_fields=["status"])
    activity.points.all().delete()
    return activity


def update_activity(activity, title=None, visibility=None, group=None, set_group=False, gear=None, set_gear=False):
    if title is not None:
        activity.title = title[:120]
    if set_group:
        _check_group(activity.user, group)
        activity.group = group
    if set_gear:
        if gear is not None and (gear.user_id != activity.user_id or gear.gear_type != RunningGear.SHOES):
            raise PermissionDenied("You can only assign your own running shoes to a run.")
        activity.gear = gear
    if visibility is not None:
        if visibility == RunningActivity.VIS_PUBLIC and not settings.ALLOW_PUBLIC_ACTIVITIES:
            raise ValidationError("Public sharing is not enabled.")
        activity.visibility = visibility
    if activity.visibility == RunningActivity.VIS_GROUP and activity.group_id is None:
        raise ValidationError("Choose a group to share with.")
    activity.save()
    return activity
