import uuid

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q


class RunningGear(models.Model):
    SHOES, SHIRT, PANTS, SHORTS, SOCKS, JACKET, WATCH, ACCESSORIES, OTHER = (
        "shoes", "shirt", "pants", "shorts", "socks", "jacket", "watch", "accessories", "other",
    )
    GEAR_CHOICES = [
        (SHOES, "Running shoes"), (SHIRT, "T-shirt / top"), (PANTS, "Pants"), (SHORTS, "Shorts"),
        (SOCKS, "Socks"), (JACKET, "Jacket"), (WATCH, "Watch"), (ACCESSORIES, "Accessories"), (OTHER, "Other"),
    ]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="running_gear")
    name = models.CharField(max_length=80)
    gear_type = models.CharField(max_length=16, choices=GEAR_CHOICES, default=SHOES)
    target_distance_km = models.PositiveSmallIntegerField(
        null=True, blank=True, default=None, validators=[MinValueValidator(200), MaxValueValidator(2000)],
    )
    is_retired = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["is_retired", "name"]

    def __str__(self):
        return self.name


class RunningActivity(models.Model):
    RECORDING, PAUSED, COMPLETED, DISCARDED = "recording", "paused", "completed", "discarded"
    STATUS_CHOICES = [(RECORDING, "Recording"), (PAUSED, "Paused"), (COMPLETED, "Completed"), (DISCARDED, "Discarded")]
    ACTIVE_STATUSES = (RECORDING, PAUSED)
    VIS_PRIVATE, VIS_GROUP, VIS_PUBLIC = "private", "group", "public"
    VISIBILITY_CHOICES = [(VIS_PRIVATE, "Only me"), (VIS_GROUP, "My group"), (VIS_PUBLIC, "Public")]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)  # non-guessable
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="activities")
    group = models.ForeignKey("groups.RunningGroup", null=True, blank=True, on_delete=models.SET_NULL,
                              related_name="activities")
    gear = models.ForeignKey(RunningGear, null=True, blank=True, on_delete=models.SET_NULL, related_name="runs")
    title = models.CharField(max_length=120, default="Run")
    started_at = models.DateTimeField()
    ended_at = models.DateTimeField(null=True, blank=True)
    distance_meters = models.FloatField(default=0)
    duration_seconds = models.PositiveIntegerField(default=0)  # active time, pauses excluded
    average_speed = models.FloatField(default=0)  # m/s
    max_speed = models.FloatField(default=0)  # m/s
    average_pace = models.FloatField(default=0)  # seconds per km
    route_polyline = models.TextField(blank=True)  # encoded, simplified, for list/preview maps
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=RECORDING)
    visibility = models.CharField(max_length=10, choices=VISIBILITY_CHOICES, default=VIS_PRIVATE)
    current_segment = models.PositiveIntegerField(default=0)  # increments on every resume
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-started_at"]
        verbose_name_plural = "running activities"
        indexes = [
            models.Index(fields=["user", "-started_at"]),
            models.Index(fields=["group", "-started_at"]),
            models.Index(fields=["visibility", "status"]),
        ]
        constraints = [
            models.CheckConstraint(check=Q(distance_meters__gte=0), name="activity_distance_nonneg"),
            models.UniqueConstraint(
                fields=["user"], condition=Q(status__in=["recording", "paused"]), name="one_active_activity_per_user"),
        ]

    def __str__(self):
        return f"{self.title} ({self.user})"

    @property
    def is_active(self):
        return self.status in self.ACTIVE_STATUSES
