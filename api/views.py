from rest_framework import viewsets

from garage.models import MaintenanceLog, Part, Tag, Vehicle

from .serializers import (
    MaintenanceLogSerializer,
    PartSerializer,
    TagSerializer,
    VehicleSerializer,
)


class VehicleViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = VehicleSerializer

    def get_queryset(self):
        return Vehicle.objects.filter(owner=self.request.user)


class PartViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = PartSerializer

    def get_queryset(self):
        return Part.objects.filter(vehicle__owner=self.request.user).prefetch_related("tags")


class MaintenanceLogViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = MaintenanceLogSerializer

    def get_queryset(self):
        return MaintenanceLog.objects.filter(vehicle__owner=self.request.user).prefetch_related(
            "tags"
        )


class TagViewSet(viewsets.ReadOnlyModelViewSet):
    """The global tag list. Tags belong to no user, so every caller sees all of them."""

    queryset = Tag.objects.all()
    serializer_class = TagSerializer
