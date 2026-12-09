from django.contrib import admin

from .models import Vehicle


@admin.register(Vehicle)
class VehicleAdmin(admin.ModelAdmin):
    list_display = ("vin", "year", "make", "model", "nickname", "owner", "budget")
    list_filter = ("make",)
    search_fields = ("vin", "make", "model", "nickname", "owner__username")
