from django.conf import settings
from django.db import models


class Notification(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications")
    kind = models.CharField(max_length=40)
    payload = models.JSONField(default=dict, blank=True)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["user", "is_read", "-created_at"])]
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.kind} -> {self.user}"

    @property
    def text(self):
        p = self.payload
        if self.kind == "invitation":
            return f"{p.get('by', 'Someone')} invited you to the group “{p.get('group', '')}”."
        if self.kind == "achievement":
            return f"Achievement unlocked: {p.get('name', '')}!"
        if self.kind == "member_joined":
            return f"{p.get('user', 'Someone')} joined “{p.get('group', '')}”."
        return p.get("message", self.kind)

    @property
    def link(self):
        return self.payload.get("url", "")
