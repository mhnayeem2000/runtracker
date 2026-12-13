from django.conf import settings
from django.db import models


class Achievement(models.Model):
    TYPES = [
        ("total_distance_km", "Total distance (km)"),
        ("single_run_km", "Single run distance (km)"),
        ("run_count", "Number of runs"),
    ]
    name = models.CharField(max_length=80, unique=True)
    description = models.TextField(blank=True)
    icon = models.CharField(max_length=40, default="bi-trophy")  # Bootstrap Icons class
    achievement_type = models.CharField(max_length=30, choices=TYPES)
    target_value = models.FloatField()

    class Meta:
        ordering = ["achievement_type", "target_value"]

    def __str__(self):
        return self.name


class UserAchievement(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="achievements")
    achievement = models.ForeignKey(Achievement, on_delete=models.CASCADE, related_name="awards")
    earned_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "achievement"], name="uniq_user_achievement")]
        ordering = ["-earned_at"]
