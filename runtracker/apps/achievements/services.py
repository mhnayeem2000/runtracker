from django.db.models import Count, Max, Sum

from apps.notifications.services import notify

from .models import Achievement, UserAchievement


def evaluate_achievements(user):
    """Award any newly satisfied achievements. Called after a run completes."""
    from apps.running.models import RunningActivity

    qs = RunningActivity.objects.filter(user=user, status=RunningActivity.COMPLETED)
    agg = qs.aggregate(total=Sum("distance_meters"), best=Max("distance_meters"), n=Count("id"))
    values = {
        "total_distance_km": (agg["total"] or 0) / 1000,
        "single_run_km": (agg["best"] or 0) / 1000,
        "run_count": agg["n"] or 0,
    }
    owned = set(UserAchievement.objects.filter(user=user).values_list("achievement_id", flat=True))
    awarded = []
    for a in Achievement.objects.exclude(id__in=owned):
        if values.get(a.achievement_type, 0) >= a.target_value:
            UserAchievement.objects.get_or_create(user=user, achievement=a)
            notify(user, "achievement", name=a.name, url="/achievements/")
            awarded.append(a)
    return awarded
