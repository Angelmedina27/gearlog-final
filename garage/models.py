from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.urls import reverse
from django.utils import timezone

from .receipts import receipt_upload_to, validate_receipt


class ReceiptMixin:
    """Helpers for the optional `receipt` file. Links always go through the ownership-checked
    receipt view named by RECEIPT_URL_NAME, never a media URL."""

    RECEIPT_URL_NAME = ""

    @property
    def receipt_url(self):
        return reverse(self.RECEIPT_URL_NAME, args=[self.pk]) if self.pk else ""

    @property
    def receipt_filename(self):
        return self.receipt.name.rsplit("/", 1)[-1] if self.receipt else ""


def receipt_field():
    return models.FileField(
        upload_to=receipt_upload_to,
        blank=True,
        validators=[validate_receipt],
        help_text="Optional image (JPG, PNG, GIF, WEBP) or PDF, up to 5 MB.",
    )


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


class Tag(models.Model):
    """A global category label (Engine, Suspension, ...). Managed only in the Django admin."""

    name = models.CharField(max_length=40, unique=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class PartQuerySet(models.QuerySet):
    def in_status_order(self):
        """Planned, Ordered, Installed, Needs Replacement; oldest first within each status."""
        order = models.Case(
            *(
                models.When(status=status, then=models.Value(i))
                for i, status in enumerate(Part.Status.values)
            ),
            output_field=models.IntegerField(),
        )
        return self.annotate(status_order=order).order_by("status_order", "created_at", "pk")


class Part(ReceiptMixin, models.Model):
    class Status(models.TextChoices):
        PLANNED = "planned", "Planned"
        ORDERED = "ordered", "Ordered"
        INSTALLED = "installed", "Installed"
        NEEDS_REPLACEMENT = "needs_replacement", "Needs Replacement"

    RECEIPT_URL_NAME = "garage:part_receipt"

    BADGE_CLASSES = {
        Status.PLANNED: "badge-info",
        Status.ORDERED: "badge-warning",
        Status.INSTALLED: "badge-success",
        Status.NEEDS_REPLACEMENT: "badge-error",
    }

    # The single source of truth for status changes: current -> {target: button label}.
    # Used by change_status(), the part row template and (later) the API.
    TRANSITIONS = {
        Status.PLANNED: {
            Status.ORDERED: "Order",
            Status.INSTALLED: "Install (bought in-store)",
        },
        Status.ORDERED: {
            Status.INSTALLED: "Install",
            Status.PLANNED: "Cancel order",
        },
        Status.INSTALLED: {
            Status.NEEDS_REPLACEMENT: "Flag: needs replacement",
        },
        Status.NEEDS_REPLACEMENT: {
            Status.INSTALLED: "Resolve",
        },
    }

    vehicle = models.ForeignKey(Vehicle, on_delete=models.CASCADE, related_name="parts")
    name = models.CharField(max_length=120)
    price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0"), message="Price cannot be negative.")],
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PLANNED)
    tags = models.ManyToManyField(Tag, blank=True, related_name="parts")
    notes = models.TextField(blank=True, help_text="Vendor, part number, anything useful.")
    date = models.DateField(default=timezone.localdate)
    replaces = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="replacements",
        help_text="The failed part this one replaces.",
    )
    receipt = receipt_field()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = PartQuerySet.as_manager()

    class Meta:
        ordering = ["created_at", "pk"]

    def __str__(self):
        return self.name

    @property
    def badge_class(self):
        return self.BADGE_CLASSES[self.status]

    @property
    def allowed_transitions(self):
        """[(target status, button label), ...] for the transitions allowed from here."""
        return list(self.TRANSITIONS.get(self.status, {}).items())

    @property
    def replacement(self):
        """The part created to replace this one, or None. Uses prefetched data when present."""
        return next(iter(self.replacements.all()), None)

    @property
    def can_create_replacement(self):
        return self.status == self.Status.NEEDS_REPLACEMENT and self.replacement is None

    def change_status(self, new_status):
        """The only way to change a part's status; rejects anything not in TRANSITIONS."""
        if new_status not in self.TRANSITIONS.get(self.status, {}):
            current = self.get_status_display()
            target = dict(self.Status.choices).get(new_status, new_status)
            raise ValidationError(
                f"A part can't go from {current} to {target}.", code="invalid_transition"
            )
        self.status = new_status
        self.save(update_fields=["status", "updated_at"])

    def create_replacement(self):
        """Create a new Planned part linked to this one, starting from its name, price and tags.

        The original keeps its status (a Needs Replacement part still counts as Spent).
        Only a Needs Replacement part without a replacement yet can get one.
        """
        # Query the database directly: a prefetched (possibly stale) cache must not decide this.
        if self.status != self.Status.NEEDS_REPLACEMENT:
            message = "Only a part that needs replacement can get a replacement."
        elif Part.objects.filter(replaces=self).exists():
            message = "This part already has a replacement."
        else:
            message = None
        if message:
            raise ValidationError(message, code="replacement_not_allowed")
        replacement = Part.objects.create(
            vehicle=self.vehicle,
            name=self.name,
            price=self.price,
            status=self.Status.PLANNED,
            replaces=self,
        )
        replacement.tags.set(self.tags.all())
        return replacement


class MaintenanceLog(ReceiptMixin, models.Model):
    """A routine service record. Its cost never touches the build budget."""

    RECEIPT_URL_NAME = "garage:maintenance_receipt"

    vehicle = models.ForeignKey(Vehicle, on_delete=models.CASCADE, related_name="maintenance_logs")
    service = models.CharField(max_length=120, help_text="e.g. Oil change, brake fluid flush.")
    date = models.DateField(default=timezone.localdate)
    mileage = models.PositiveIntegerField(help_text="Odometer reading at the time of service.")
    cost = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0"), message="Cost cannot be negative.")],
    )
    tags = models.ManyToManyField(Tag, blank=True, related_name="maintenance_logs")
    notes = models.TextField(blank=True, help_text="Shop, parts used, anything useful.")
    receipt = receipt_field()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-date", "-created_at", "-pk"]

    def __str__(self):
        return f"{self.service} ({self.date})"
