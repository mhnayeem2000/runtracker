from django.urls import path
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.services import set_account_active
from apps.core.permissions import IsSuperAdmin

from . import selectors


class SummaryView(APIView):
    def get(self, request):
        return Response(selectors.summary(request.user))


class WeeklyView(APIView):
    def get(self, request):
        return Response(selectors.weekly_series(request.user))


class MonthlyView(APIView):
    def get(self, request):
        return Response(selectors.monthly_series(request.user))


class RecordsView(APIView):
    def get(self, request):
        r = selectors.personal_records(request.user)
        f = lambda a, k: {"activity_id": str(a.id), "value": getattr(a, k)} if a else None  # noqa: E731
        return Response({"longest_distance_m": f(r["longest"], "distance_meters"),
                         "longest_time_s": f(r["longest_time"], "duration_seconds"),
                         "fastest_pace_s_per_km": f(r["fastest"], "average_pace"),
                         "top_speed_mps": f(r["top_speed"], "max_speed")})


class PlatformStatsView(APIView):
    permission_classes = [IsSuperAdmin]

    def get(self, request):
        return Response(selectors.platform_stats())


class SetActiveView(APIView):
    permission_classes = [IsSuperAdmin]
    active = True

    def post(self, request, user_id):
        from django.contrib.auth import get_user_model
        from rest_framework.exceptions import NotFound

        u = get_user_model().objects.filter(pk=user_id).first()
        if not u:
            raise NotFound()
        if u.pk == request.user.pk and not self.active:
            return Response({"detail": "Cannot suspend yourself."}, status=400)
        set_account_active(u, self.active)
        return Response(status=204)


urlpatterns = [
    path("stats/summary/", SummaryView.as_view()),
    path("stats/weekly/", WeeklyView.as_view()),
    path("stats/monthly/", MonthlyView.as_view()),
    path("stats/records/", RecordsView.as_view()),
    path("admin/stats/", PlatformStatsView.as_view()),
    path("admin/users/<int:user_id>/suspend/", SetActiveView.as_view(active=False)),
    path("admin/users/<int:user_id>/activate/", SetActiveView.as_view(active=True)),
]
