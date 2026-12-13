from django.urls import path
from rest_framework import serializers
from rest_framework.generics import RetrieveUpdateAPIView
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView


class AuthThrottleMixin:
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"


class TokenObtain(AuthThrottleMixin, TokenObtainPairView):
    pass


class TokenRefresh(AuthThrottleMixin, TokenRefreshView):
    pass


class LogoutView(APIView):
    def post(self, request):
        try:
            RefreshToken(request.data.get("refresh", "")).blacklist()
        except TokenError:
            pass
        return Response(status=204)


class MeSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    username = serializers.CharField(read_only=True)
    email = serializers.EmailField()
    first_name = serializers.CharField(required=False, allow_blank=True)
    last_name = serializers.CharField(required=False, allow_blank=True)
    preferred_unit = serializers.ChoiceField(choices=["km", "mi"], source="profile.preferred_unit", required=False)

    def validate_email(self, value):
        from django.contrib.auth import get_user_model

        qs = get_user_model().objects.filter(email__iexact=value).exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("This email is already used.")
        return value.lower()

    def update(self, instance, validated):
        profile = validated.pop("profile", {})
        for k, v in validated.items():
            setattr(instance, k, v)
        instance.save()
        for k, v in profile.items():
            setattr(instance.profile, k, v)
        if profile:
            instance.profile.save()
        return instance


class MeView(RetrieveUpdateAPIView):
    serializer_class = MeSerializer

    def get_object(self):
        return self.request.user


urlpatterns = [
    path("auth/token/", TokenObtain.as_view()),
    path("auth/token/refresh/", TokenRefresh.as_view()),
    path("auth/logout/", LogoutView.as_view()),
    path("me/", MeView.as_view()),
]
