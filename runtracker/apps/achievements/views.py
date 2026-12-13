from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from .models import Achievement, UserAchievement


@login_required
def listing(request):
    earned = {ua.achievement_id: ua.earned_at for ua in UserAchievement.objects.filter(user=request.user)}
    items = [{"a": a, "earned_at": earned.get(a.id)} for a in Achievement.objects.all()]
    return render(request, "dashboard/achievements.html", {"items": items})
