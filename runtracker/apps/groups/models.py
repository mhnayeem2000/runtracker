from django.conf import settings
from django.db import models
from django.db.models import Q


class RunningGroup(models.Model):
    name = models.CharField(max_length=80)
    description = models.TextField(blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_groups")
    # True = invitation-only and invisible to non-members (default). False is reserved for
    # future discoverable groups; there is no public join flow yet.
    is_private = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class GroupMembership(models.Model):
    ADMIN, MEMBER = "admin", "member"
    ACTIVE, SUSPENDED, REMOVED = "active", "suspended", "removed"
    ROLE_CHOICES = [(ADMIN, "Group admin"), (MEMBER, "Member")]
    STATUS_CHOICES = [(ACTIVE, "Active"), (SUSPENDED, "Suspended"), (REMOVED, "Removed")]

    group = models.ForeignKey(RunningGroup, on_delete=models.CASCADE, related_name="memberships")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="group_memberships")
    role = models.CharField(max_length=10, choices=ROLE_CHOICES, default=MEMBER)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=ACTIVE)
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["group", "user"], name="uniq_group_user")]
        indexes = [models.Index(fields=["user", "status"]), models.Index(fields=["group", "status"])]

    def __str__(self):
        return f"{self.user} in {self.group} ({self.role})"


class GroupInvitation(models.Model):
    PENDING, ACCEPTED, REJECTED, EXPIRED = "pending", "accepted", "rejected", "expired"

    group = models.ForeignKey(RunningGroup, on_delete=models.CASCADE, related_name="invitations")
    invited_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="sent_invitations")
    email = models.EmailField()
    token_hash = models.CharField(max_length=64, unique=True)  # sha256 of the emailed token
    status = models.CharField(max_length=10, default=PENDING)
    expires_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["email", "status"])]


class GroupCompetition(models.Model):
    PERIODS = [("weekly", "Weekly"), ("monthly", "Monthly"), ("custom", "Custom")]
    METRICS = [("distance", "Distance"), ("time", "Time"), ("runs", "Number of runs")]

    group = models.ForeignKey(RunningGroup, on_delete=models.CASCADE, related_name="competitions")
    name = models.CharField(max_length=80)
    period = models.CharField(max_length=10, choices=PERIODS, default="custom")
    starts_on = models.DateField()
    ends_on = models.DateField()
    metric = models.CharField(max_length=10, choices=METRICS, default="distance")

    class Meta:
        constraints = [models.CheckConstraint(check=Q(ends_on__gte=models.F("starts_on")), name="competition_dates_ok")]
        ordering = ["-starts_on"]
