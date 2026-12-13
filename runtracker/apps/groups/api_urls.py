from django.urls import path
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied as DRFPermissionDenied
from rest_framework.exceptions import ValidationError as DRFValidationError
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from . import selectors, services
from .models import GroupMembership


class GroupListSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    name = serializers.CharField(max_length=80)
    description = serializers.CharField(required=False, allow_blank=True)
    is_private = serializers.BooleanField(required=False, default=True)


class GroupsView(APIView):
    def get(self, request):
        return Response(GroupListSerializer(selectors.groups_for(request.user), many=True).data)

    def post(self, request):
        s = GroupListSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        g = services.create_group(request.user, **s.validated_data)
        return Response(GroupListSerializer(g).data, status=201)


class LeaderboardView(APIView):
    def get(self, request, pk):
        group, _ = selectors.get_group_for_member(request.user, pk)
        period = request.query_params.get("period", "weekly")
        if period not in ("weekly", "monthly"):
            period = "weekly"
        start, end, board = selectors.board_for_period(group, period)
        return Response({"period": period, "start": start, "end": end, "results": [
            {"rank": r["rank"], "user_id": r["user"].pk, "username": r["user"].get_username(),
             "distance_m": r["distance_m"], "duration_s": r["duration_s"], "runs": r["runs"]} for r in board]})


class InviteView(APIView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "invite"

    def post(self, request, pk):
        group, _ = selectors.get_group_for_admin(request.user, pk)
        s = serializers.EmailField().run_validation(request.data.get("email", ""))
        try:
            services.invite_by_email(group, request.user, s)
        except Exception as e:  # django ValidationError
            raise DRFValidationError(getattr(e, "messages", [str(e)]))
        return Response(status=201)


class InvitationResponseView(APIView):
    accept = True

    def post(self, request, token):
        from django.core.exceptions import PermissionDenied, ValidationError
        try:
            services.respond_to_invitation(token, request.user, self.accept)
        except ValidationError as e:
            raise DRFValidationError(e.messages)
        except PermissionDenied as e:
            raise DRFPermissionDenied(str(e))
        return Response(status=204)


class MembersView(APIView):
    def get(self, request, pk):
        group, _ = selectors.get_group_for_member(request.user, pk)
        return Response([{"user_id": m.user_id, "username": m.user.get_username(), "role": m.role}
                         for m in selectors.active_members(group)])

    def delete(self, request, pk, uid):
        group, _ = selectors.get_group_for_admin(request.user, pk)
        try:
            services.remove_member(group, request.user, uid)
        except Exception as e:
            raise DRFValidationError(getattr(e, "messages", [str(e)]))
        return Response(status=204)


urlpatterns = [
    path("groups/", GroupsView.as_view()),
    path("groups/<int:pk>/leaderboard/", LeaderboardView.as_view()),
    path("groups/<int:pk>/members/", MembersView.as_view()),
    path("groups/<int:pk>/members/<int:uid>/", MembersView.as_view()),
    path("groups/<int:pk>/invitations/", InviteView.as_view()),
    path("invitations/<str:token>/accept/", InvitationResponseView.as_view(accept=True)),
    path("invitations/<str:token>/reject/", InvitationResponseView.as_view(accept=False)),
]
