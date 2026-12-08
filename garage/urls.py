from django.urls import path
from django.views.generic import RedirectView

from . import views

app_name = "garage"

urlpatterns = [
    path("", RedirectView.as_view(pattern_name="garage:vehicle_list"), name="home"),
    path("vehicles/", views.vehicle_list, name="vehicle_list"),
]
