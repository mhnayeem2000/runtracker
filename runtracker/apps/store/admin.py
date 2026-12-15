from django.contrib import admin

from .forms import GearProductAdminForm
from .models import GearProduct


@admin.register(GearProduct)
class GearProductAdmin(admin.ModelAdmin):
    form = GearProductAdminForm
    list_display = ("title", "price", "is_active", "sort_order", "created_at")
    list_editable = ("is_active", "sort_order")
    list_filter = ("is_active",)
    search_fields = ("title", "description")
    ordering = ("sort_order", "-created_at")
