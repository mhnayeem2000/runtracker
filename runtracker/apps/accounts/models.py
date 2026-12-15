from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class UserProfile(models.Model):
    UNIT_CHOICES = [("km", "Kilometres"), ("mi", "Miles")]
    GENDER_CHOICES = [("female", "Female"), ("male", "Male"), ("other", "Other"), ("na", "Prefer not to say")]

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile")
    profile_picture = models.ImageField(upload_to="avatars/", blank=True)
    weekly_goal_km = models.PositiveSmallIntegerField(
        "Weekly distance goal (km)", default=10, validators=[MinValueValidator(1), MaxValueValidator(300)],
        help_text="Set a weekly distance target between 1 and 300 km.")
    date_of_birth = models.DateField(null=True, blank=True)
    gender = models.CharField(max_length=10, choices=GENDER_CHOICES, blank=True)
    height_cm = models.PositiveSmallIntegerField("Height (cm)", null=True, blank=True)
    weight_kg = models.DecimalField("Weight (kg)", max_digits=5, decimal_places=1, null=True, blank=True)
    bio = models.TextField(max_length=500, blank=True)
    preferred_unit = models.CharField(max_length=2, choices=UNIT_CHOICES, default="km")
    # Privacy zone: hide the first/last N metres of routes shown to OTHER users.
    hide_start_end = models.BooleanField(default=True)
    privacy_zone_meters = models.PositiveIntegerField(default=200)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Profile<{self.user}>"
