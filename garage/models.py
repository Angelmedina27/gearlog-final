from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models


class Vehicle(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="vehicles"
    )
    vin = models.CharField("VIN", max_length=17)
    year = models.PositiveSmallIntegerField()
    make = models.CharField(max_length=60)
    model = models.CharField(max_length=60)
    engine_displacement_l = models.CharField("Displacement (L)", max_length=20, blank=True)
    engine_cylinders = models.CharField("Cylinders", max_length=20, blank=True)
    engine_model = models.CharField("Engine model", max_length=60, blank=True)
    nickname = models.CharField(max_length=60, blank=True)
    budget = models.DecimalField(
        "Build budget",
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(0)],
        help_text="Leave empty for no budget.",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["owner", "vin"], name="unique_vin_per_owner"),
        ]

    def __str__(self):
        return self.display_name

    @property
    def display_name(self):
        base = f"{self.year} {self.make} {self.model}"
        return f"{self.nickname} ({base})" if self.nickname else base
