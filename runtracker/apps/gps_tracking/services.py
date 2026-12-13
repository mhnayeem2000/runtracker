from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.running.models import RunningActivity

from .models import GPSPoint


@transaction.atomic
def ingest_points(activity, points):
    """Idempotently store a batch of validated points. Returns the list of seqs
    the client may delete from its local buffer (new AND already-stored)."""
    if activity.status == RunningActivity.DISCARDED:
        raise ValidationError("This run was discarded.")
    if activity.status == RunningActivity.COMPLETED:
        # Late offline sync is allowed for 24h after the run ended.
        if activity.ended_at and timezone.now() - activity.ended_at > timedelta(days=1):
            raise ValidationError("This run is closed for new points.")
    GPSPoint.objects.bulk_create(
        [GPSPoint(activity=activity, seq=p["seq"], segment=p.get("segment", 0), latitude=p["latitude"],
                  longitude=p["longitude"], altitude=p.get("altitude"), speed=p.get("speed"),
                  accuracy=p["accuracy"], recorded_at=p["recorded_at"]) for p in points],
        ignore_conflicts=True, batch_size=500)
    if activity.status == RunningActivity.COMPLETED:
        from apps.running.services import recompute_stats

        recompute_stats(activity)
    return [p["seq"] for p in points]
