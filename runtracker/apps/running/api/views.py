from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import HttpResponse
from rest_framework.exceptions import NotFound
from rest_framework.exceptions import PermissionDenied as DRFPermissionDenied
from rest_framework.exceptions import ValidationError as DRFValidationError
from rest_framework.generics import ListAPIView
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.gps_tracking.api.serializers import BatchSerializer
from apps.gps_tracking.services import ingest_points
from apps.running import selectors, services
from apps.running.models import RunningActivity

from .serializers import ActivitySerializer


def _wrap(fn, *a, **kw):
    try:
        return fn(*a, **kw)
    except ValidationError as e:
        raise DRFValidationError(e.messages)
    except PermissionDenied as e:
        raise DRFPermissionDenied(str(e))


class ActivityListCreate(APIView):
    def get(self, request):
        from rest_framework.pagination import PageNumberPagination

        qs = selectors.user_history(request.user)
        df, dt = request.query_params.get("date_from"), request.query_params.get("date_to")
        if df:
            qs = qs.filter(started_at__date__gte=df)
        if dt:
            qs = qs.filter(started_at__date__lte=dt)
        pager = PageNumberPagination()
        page = pager.paginate_queryset(qs, request, view=self)
        return pager.get_paginated_response(ActivitySerializer(page, many=True).data)

    def post(self, request):
        s = ActivitySerializer(data=request.data, context={"request": request})
        s.is_valid(raise_exception=True)
        d = s.validated_data
        a = _wrap(services.start_activity, request.user, d.get("title", "Run"),
                  d.get("visibility", RunningActivity.VIS_PRIVATE), d.get("group"))
        return Response(ActivitySerializer(a).data, status=201)


class ActivityDetail(APIView):
    def get(self, request, pk):
        return Response(ActivitySerializer(selectors.get_visible_activity(request.user, pk)).data)

    def patch(self, request, pk):
        a = selectors.get_own_activity(request.user, pk)
        s = ActivitySerializer(a, data=request.data, partial=True, context={"request": request})
        s.is_valid(raise_exception=True)
        d = s.validated_data
        _wrap(services.update_activity, a, d.get("title"), d.get("visibility"), d.get("group"), "group" in d)
        return Response(ActivitySerializer(a).data)

    def delete(self, request, pk):
        selectors.get_own_activity(request.user, pk).delete()
        return Response(status=204)


class ActivityAction(APIView):
    action = None

    def post(self, request, pk):
        a = selectors.get_own_activity(request.user, pk)
        fn = {"pause": services.pause_activity, "resume": services.resume_activity,
              "finish": services.finish_activity, "discard": services.discard_activity}[self.action]
        _wrap(fn, a)
        a.refresh_from_db()
        return Response(ActivitySerializer(a).data)


class PointsIngest(APIView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "points"

    def post(self, request, pk):
        a = selectors.get_own_activity(request.user, pk)
        s = BatchSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        acked = _wrap(ingest_points, a, s.validated_data["points"])
        return Response({"acked": acked, "status": a.status, "current_segment": a.current_segment})


class RouteView(APIView):
    def get(self, request, pk):
        a = selectors.get_visible_activity(request.user, pk)  # privacy enforced here
        return Response({"id": str(a.id), "segments": selectors.route_segments(a, request.user)})


class MyRoutesView(APIView):
    """Owner's saved routes (encoded polylines) for the routes overview map."""

    def get(self, request):
        qs = selectors.user_history(request.user).exclude(route_polyline="")[:60]
        return Response([{"id": str(a.id), "title": a.title, "started_at": a.started_at,
                          "distance_m": a.distance_meters, "polyline": a.route_polyline} for a in qs])
