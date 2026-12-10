from rest_framework import serializers

from garage.models import MaintenanceLog, Part, Tag, Vehicle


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


class PartSerializer(serializers.ModelSerializer):
    class Meta:
        model = Part
        fields = ["id", "vehicle", "name", "price", "status", "tags", "notes", "replaces"]


class MaintenanceLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = MaintenanceLog
        fields = ["id", "vehicle", "service", "date", "mileage", "cost", "tags", "notes"]


class TagSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tag
        fields = ["id", "name"]
