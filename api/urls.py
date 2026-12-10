from django.urls import include, path
from rest_framework.authtoken.views import obtain_auth_token
from rest_framework.routers import DefaultRouter

from . import views

app_name = "api"

router = DefaultRouter()
router.register("vehicles", views.VehicleViewSet, basename="vehicle")
router.register("parts", views.PartViewSet, basename="part")
router.register("maintenance-logs", views.MaintenanceLogViewSet, basename="maintenance-log")
router.register("tags", views.TagViewSet, basename="tag")

urlpatterns = [
    path("token/", obtain_auth_token, name="token"),
    path("", include(router.urls)),
]
