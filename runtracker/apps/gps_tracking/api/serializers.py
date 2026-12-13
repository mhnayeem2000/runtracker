from datetime import timedelta

from django.conf import settings
from django.utils import timezone
from rest_framework import serializers


class PointSerializer(serializers.Serializer):
    seq = serializers.IntegerField(min_value=0, max_value=10_000_000)
    segment = serializers.IntegerField(min_value=0, max_value=10_000, default=0)
    latitude = serializers.FloatField(min_value=-90, max_value=90)
    longitude = serializers.FloatField(min_value=-180, max_value=180)
    altitude = serializers.FloatField(required=False, allow_null=True, min_value=-1000, max_value=10000)
    speed = serializers.FloatField(required=False, allow_null=True, min_value=0, max_value=200)
    accuracy = serializers.FloatField(min_value=0, max_value=100000)
    recorded_at = serializers.DateTimeField()

    def validate_recorded_at(self, v):
        now = timezone.now()
        if v > now + timedelta(minutes=5):
            raise serializers.ValidationError("Timestamp is in the future.")
        if v < now - timedelta(days=7):
            raise serializers.ValidationError("Timestamp is too old.")
        return v


class BatchSerializer(serializers.Serializer):
    points = PointSerializer(many=True, allow_empty=False, max_length=settings.GPS_MAX_BATCH)
