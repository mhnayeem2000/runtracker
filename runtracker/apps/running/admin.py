from django.contrib import admin

from .models import RunningActivity, RunningGear


@admin.register(RunningActivity)
class RunningActivityAdmin(admin.ModelAdmin):
    list_display = ("title", "user", "status", "visibility", "distance_meters", "started_at")
    list_filter = ("status", "visibility")
    exclude = ("route_polyline",)  # keep the admin UI light; GPS points are not exposed here


@admin.register(RunningGear)
class RunningGearAdmin(admin.ModelAdmin):
    list_display = ("name", "gear_type", "user", "target_distance_km", "is_retired", "created_at")
    search_fields = ("name", "user__username")
    list_filter = ("gear_type", "is_retired")
