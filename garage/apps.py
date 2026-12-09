from django.apps import AppConfig


class GarageConfig(AppConfig):
    name = "garage"

    def ready(self):
        from . import signals  # noqa: F401  (connects the receipt cleanup handlers)
