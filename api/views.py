from django.core.exceptions import ValidationError
from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from garage.budget import budget_for
from garage.models import MaintenanceLog, Part, Tag, Vehicle

from .serializers import (
    BudgetSerializer,
    MaintenanceLogSerializer,
    PartSerializer,
    PartStatusSerializer,
    TagSerializer,
    VehicleSerializer,
)


class VehicleViewSet(viewsets.ModelViewSet):
    serializer_class = VehicleSerializer

    def get_queryset(self):
        return Vehicle.objects.filter(owner=self.request.user)

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)

    @action(detail=True, methods=["get"])
    def budget(self, request, pk=None):
        """The vehicle's live build-budget figures, from the same calculation as the web page."""
        return Response(BudgetSerializer(budget_for(self.get_object())).data)


class PartViewSet(viewsets.ModelViewSet):
    serializer_class = PartSerializer

    def get_queryset(self):
        return Part.objects.filter(vehicle__owner=self.request.user).prefetch_related("tags")

    @action(detail=True, methods=["post"])
    def status(self, request, pk=None):
        """Move the part to `status`, using the same transition table as the website."""
        part = self.get_object()
        body = PartStatusSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        try:
            part.change_status(body.validated_data["status"])
        except ValidationError as exc:
            raise serializers.ValidationError({"status": exc.messages}) from exc
        return Response(self.get_serializer(part).data)


class MaintenanceLogViewSet(viewsets.ModelViewSet):
    serializer_class = MaintenanceLogSerializer

    def get_queryset(self):
        return MaintenanceLog.objects.filter(vehicle__owner=self.request.user).prefetch_related(
            "tags"
        )


class TagViewSet(viewsets.ReadOnlyModelViewSet):
    """The global tag list. Tags belong to no user, so every caller sees all of them."""

    queryset = Tag.objects.all()
    serializer_class = TagSerializer
