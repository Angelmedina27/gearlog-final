from django.urls import path
from django.views.generic import RedirectView

from . import views

app_name = "garage"

urlpatterns = [
    path("", RedirectView.as_view(pattern_name="garage:vehicle_list"), name="home"),
    path("vehicles/", views.vehicle_list, name="vehicle_list"),
    path("vehicles/new/", views.vehicle_create, name="vehicle_create"),
    path("vehicles/decode-vin/", views.vehicle_decode_vin, name="vehicle_decode_vin"),
    path("vehicles/<int:pk>/", views.vehicle_detail, name="vehicle_detail"),
    path("vehicles/<int:pk>/edit/", views.vehicle_edit, name="vehicle_edit"),
    path("vehicles/<int:pk>/delete/", views.vehicle_delete, name="vehicle_delete"),
    path("vehicles/<int:pk>/budget/", views.vehicle_budget, name="vehicle_budget"),
    path("vehicles/<int:pk>/parts/new/", views.part_create, name="part_create"),
    path("parts/<int:pk>/edit/", views.part_edit, name="part_edit"),
    path("parts/<int:pk>/delete/", views.part_delete, name="part_delete"),
    path("parts/<int:pk>/price/", views.part_price, name="part_price"),
    path("parts/<int:pk>/status/", views.part_status, name="part_status"),
    path("parts/<int:pk>/replacement/", views.part_replacement, name="part_replacement"),
    path("parts/<int:pk>/receipt/", views.part_receipt, name="part_receipt"),
    path("vehicles/<int:pk>/maintenance/new/", views.maintenance_create, name="maintenance_create"),
    path("maintenance/<int:pk>/edit/", views.maintenance_edit, name="maintenance_edit"),
    path("maintenance/<int:pk>/delete/", views.maintenance_delete, name="maintenance_delete"),
    path("maintenance/<int:pk>/receipt/", views.maintenance_receipt, name="maintenance_receipt"),
    path("history/", views.history, name="history"),
]
