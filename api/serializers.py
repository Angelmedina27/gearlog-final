from rest_framework import serializers

from garage.forms import VIN_PATTERN
from garage.models import MaintenanceLog, Part, Tag, Vehicle


class OwnVehicleField(serializers.PrimaryKeyRelatedField):
    """A vehicle ID that must belong to the requesting user; anyone else's looks nonexistent."""

    def get_queryset(self):
        return Vehicle.objects.filter(owner=self.context["request"].user)


class VehicleSerializer(serializers.ModelSerializer):
    class Meta:
        model = Vehicle
        fields = [
            "id",
            "vin",
            "year",
            "make",
            "model",
            "engine_displacement_l",
            "engine_cylinders",
            "engine_model",
            "nickname",
            "budget",
            "created_at",
            "updated_at",
        ]

    def validate_vin(self, value):
        """Same rules as the web form: 17 characters, no I/O/Q, unique in the caller's garage."""
        vin = value.strip().upper()
        if not VIN_PATTERN.fullmatch(vin):
            raise serializers.ValidationError(
                "A VIN is exactly 17 letters and digits, and never uses I, O or Q."
            )
        owner = self.context["request"].user
        duplicates = Vehicle.objects.filter(owner=owner, vin=vin)
        if self.instance is not None:
            duplicates = duplicates.exclude(pk=self.instance.pk)
        if duplicates.exists():
            raise serializers.ValidationError("This VIN is already in your garage.")
        return vin


class PartSerializer(serializers.ModelSerializer):
    vehicle = OwnVehicleField()

    class Meta:
        model = Part
        fields = ["id", "vehicle", "name", "price", "status", "tags", "notes", "replaces"]
        # Status changes only through the status action (Part.change_status()), and the
        # `replaces` link is set only by "Create replacement" on the website.
        read_only_fields = ["status", "replaces"]


class BudgetSerializer(serializers.Serializer):
    """The six build-budget figures from garage.budget.budget_for(); read-only."""

    budget = serializers.DecimalField(max_digits=12, decimal_places=2, allow_null=True)
    spent = serializers.DecimalField(max_digits=12, decimal_places=2)
    committed = serializers.DecimalField(max_digits=12, decimal_places=2)
    planned = serializers.DecimalField(max_digits=12, decimal_places=2)
    available_now = serializers.DecimalField(max_digits=12, decimal_places=2, allow_null=True)
    after_plans = serializers.DecimalField(max_digits=12, decimal_places=2, allow_null=True)


class PartStatusSerializer(serializers.Serializer):
    """The body of the part status action: the target status."""

    status = serializers.CharField(allow_blank=True)


class MaintenanceLogSerializer(serializers.ModelSerializer):
    vehicle = OwnVehicleField()

    class Meta:
        model = MaintenanceLog
        fields = ["id", "vehicle", "service", "date", "mileage", "cost", "tags", "notes"]


class TagSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tag
        fields = ["id", "name"]
