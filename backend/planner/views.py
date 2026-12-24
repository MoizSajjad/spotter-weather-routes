from datetime import timedelta

from django.utils import timezone
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from . import geocoding, services
from .errors import PlanError


class PlaceSerializer(serializers.Serializer):
    lat = serializers.FloatField(min_value=24, max_value=50)
    lon = serializers.FloatField(min_value=-125, max_value=-66)


class PlanSerializer(serializers.Serializer):
    origin = PlaceSerializer()
    destination = PlaceSerializer()
    departure = serializers.DateTimeField()
    load_lbs = serializers.FloatField(min_value=0, max_value=80_000)
    interval = serializers.ChoiceField(choices=[10, 25, 50], default=25)

    def validate_departure(self, value):
        if value < timezone.now() - timedelta(hours=1):
            raise serializers.ValidationError("Departure is in the past.")
        return value


class PlanView(APIView):
    """POST a trip; returns three routes with weather risk, a recommendation and heatmap data."""

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "plan"

    def post(self, request):
        trip = PlanSerializer(data=request.data)
        trip.is_valid(raise_exception=True)
        try:
            return Response(services.plan(**trip.validated_data))
        except PlanError as exc:
            return Response({"error": str(exc)}, status=exc.status)


class PlacesView(APIView):
    """GET ?q= for address suggestions."""

    def get(self, request):
        text = request.query_params.get("q", "").strip()
        if len(text) < 3:
            return Response([])
        try:
            return Response(geocoding.search(text[:200]))
        except PlanError as exc:
            return Response({"error": str(exc)}, status=exc.status)
