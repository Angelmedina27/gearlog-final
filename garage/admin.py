from django.contrib import admin

from .models import MaintenanceLog, Part, Tag, Vehicle


@admin.register(Vehicle)
class VehicleAdmin(admin.ModelAdmin):
    list_display = ("vin", "year", "make", "model", "nickname", "owner", "budget")
    list_filter = ("make",)
    search_fields = ("vin", "make", "model", "nickname", "owner__username")


@admin.register(Tag)
class TagAdmin(admin.ModelAdmin):
    list_display = ("name",)
    search_fields = ("name",)


@admin.register(Part)
class PartAdmin(admin.ModelAdmin):
    list_display = ("name", "vehicle", "status", "price", "date")
    list_filter = ("status", "tags")
    search_fields = ("name", "notes", "vehicle__vin", "vehicle__make", "vehicle__model")
    filter_horizontal = ("tags",)


@admin.register(MaintenanceLog)
class MaintenanceLogAdmin(admin.ModelAdmin):
    list_display = ("service", "vehicle", "date", "mileage", "cost")
    list_filter = ("tags",)
    search_fields = ("service", "notes", "vehicle__vin", "vehicle__make", "vehicle__model")
    filter_horizontal = ("tags",)
