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
]
