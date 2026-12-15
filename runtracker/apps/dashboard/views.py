from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required, user_passes_test
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.accounts.services import set_account_active
from apps.groups.selectors import board_for_period, groups_for
from apps.running.models import RunningActivity
from apps.store.models import GearProduct

from . import selectors


@login_required
def home(request):
    recent = RunningActivity.objects.filter(user=request.user, status="completed")[:5]
    groups = list(groups_for(request.user)[:3])
    boards = []
    for g in groups:
        _, _, board = board_for_period(g, "weekly")
        boards.append({"group": g, "rows": board[:5]})
    return render(request, "dashboard/home.html", {
        "summary": selectors.summary(request.user),
        "records": selectors.personal_records(request.user),
        "weekly_goal": selectors.weekly_goal_progress(request.user),
        "running_streak": selectors.running_streak(request.user),
        "weekly": selectors.weekly_series(request.user),
        "monthly": selectors.monthly_series(request.user),
        "recent": recent, "boards": boards,
        "featured_products": GearProduct.objects.filter(is_active=True)[:12],
    })


superuser_required = user_passes_test(lambda u: u.is_authenticated and u.is_superuser)


@superuser_required
def platform_admin(request):
    User = get_user_model()
    users = User.objects.order_by("-date_joined")[:200]
    return render(request, "dashboard/platform.html", {"stats": selectors.platform_stats(), "users": users})


@superuser_required
@require_POST
def toggle_user(request, user_id):
    target = get_object_or_404(get_user_model(), pk=user_id)
    if target.pk == request.user.pk:
        messages.error(request, "You cannot suspend your own account.")
    else:
        set_account_active(target, not target.is_active)
        messages.success(request, f"{target.get_username()} is now {'active' if target.is_active else 'suspended'}.")
    return redirect("dashboard:platform")
