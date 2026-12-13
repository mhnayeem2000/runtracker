from django.db import models
from django.db.models import Q


class GPSPoint(models.Model):
    activity = models.ForeignKey("running.RunningActivity", on_delete=models.CASCADE, related_name="points")
    seq = models.PositiveIntegerField()  # client-generated, monotonically increasing => idempotent uploads
    segment = models.PositiveIntegerField(default=0)  # increments after each pause/resume
    latitude = models.FloatField()
    longitude = models.FloatField()
    altitude = models.FloatField(null=True, blank=True)
    speed = models.FloatField(null=True, blank=True)  # m/s as reported by the device
    accuracy = models.FloatField()  # metres (horizontal)
    recorded_at = models.DateTimeField()

    class Meta:
        ordering = ["seq"]
        constraints = [
            models.UniqueConstraint(fields=["activity", "seq"], name="uniq_activity_seq"),
            models.CheckConstraint(check=Q(latitude__gte=-90, latitude__lte=90), name="gps_lat_range"),
            models.CheckConstraint(check=Q(longitude__gte=-180, longitude__lte=180), name="gps_lon_range"),
        ]
        indexes = [models.Index(fields=["activity", "recorded_at"])]
