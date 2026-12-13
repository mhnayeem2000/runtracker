from django.contrib import admin

from .models import RunningActivity


@admin.register(RunningActivity)
class RunningActivityAdmin(admin.ModelAdmin):
    list_display = ("title", "user", "status", "visibility", "distance_meters", "started_at")
    list_filter = ("status", "visibility")
    exclude = ("route_polyline",)  # keep the admin UI light; GPS points are not exposed here
