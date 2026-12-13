from rest_framework import serializers

from apps.running.models import RunningActivity


class ActivitySerializer(serializers.ModelSerializer):
    class Meta:
        model = RunningActivity
        fields = ["id", "title", "group", "status", "visibility", "started_at", "ended_at", "distance_meters",
                  "duration_seconds", "average_speed", "max_speed", "average_pace", "current_segment", "created_at"]
        read_only_fields = ["id", "status", "started_at", "ended_at", "distance_meters", "duration_seconds",
                            "average_speed", "max_speed", "average_pace", "current_segment", "created_at"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get("request")
        if request is not None and "group" in self.fields:
            # Only groups the caller actively belongs to are valid choices (no existence leak).
            from apps.groups.selectors import groups_for

            self.fields["group"].queryset = groups_for(request.user)
