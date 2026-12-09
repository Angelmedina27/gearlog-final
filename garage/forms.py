import re

from django import forms

from .models import MaintenanceLog, Part, Vehicle
from .receipts import CONTENT_CHECKS

# Hint for the browser's file picker; the server-side validator is what actually enforces it.
RECEIPT_ACCEPT = ",".join(CONTENT_CHECKS)

# 17 characters: digits and capital letters except I, O and Q.
VIN_PATTERN = re.compile(r"[A-HJ-NPR-Z0-9]{17}")


class VehicleForm(forms.ModelForm):
    class Meta:
        model = Vehicle
        fields = [
            "vin",
            "year",
            "make",
            "model",
            "engine_displacement_l",
            "engine_cylinders",
            "engine_model",
            "nickname",
            "budget",
        ]

    def __init__(self, *args, owner, **kwargs):
        super().__init__(*args, **kwargs)
        self.owner = owner
        self.instance.owner = owner
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "input w-full")
        self.fields["vin"].widget.attrs.update(
            {"class": "input w-full font-mono uppercase", "maxlength": 17, "autocomplete": "off"}
        )

    def clean_vin(self):
        vin = self.cleaned_data["vin"].strip().upper()
        if not VIN_PATTERN.fullmatch(vin):
            raise forms.ValidationError(
                "A VIN is exactly 17 letters and digits, and never uses I, O or Q."
            )
        duplicates = Vehicle.objects.filter(owner=self.owner, vin=vin).exclude(pk=self.instance.pk)
        if duplicates.exists():
            raise forms.ValidationError("This VIN is already in your garage.")
        return vin


class ReceiptFormMixin:
    @property
    def current_receipt_name(self):
        """File name of the receipt already stored (not a just-rejected upload), or ""."""
        stored = self.initial.get("receipt")
        return stored.name.rsplit("/", 1)[-1] if stored else ""


class PartForm(ReceiptFormMixin, forms.ModelForm):
    """Add/edit a part's details. Status is deliberately not a field: new parts start Planned."""

    class Meta:
        model = Part
        fields = ["name", "price", "date", "tags", "notes", "receipt"]
        widgets = {
            "name": forms.TextInput(attrs={"class": "input w-full"}),
            "price": forms.NumberInput(attrs={"class": "input w-full", "step": "0.01", "min": "0"}),
            "date": forms.DateInput(attrs={"class": "input w-full", "type": "date"}),
            "tags": forms.CheckboxSelectMultiple,
            "notes": forms.Textarea(attrs={"class": "textarea w-full", "rows": 2}),
            "receipt": forms.ClearableFileInput(
                attrs={"class": "file-input w-full", "accept": RECEIPT_ACCEPT}
            ),
        }


class MaintenanceLogForm(ReceiptFormMixin, forms.ModelForm):
    """Add/edit a routine maintenance log."""

    class Meta:
        model = MaintenanceLog
        fields = ["service", "date", "mileage", "cost", "tags", "notes", "receipt"]
        widgets = {
            "service": forms.TextInput(attrs={"class": "input w-full"}),
            "date": forms.DateInput(attrs={"class": "input w-full", "type": "date"}),
            "mileage": forms.NumberInput(attrs={"class": "input w-full", "min": "0"}),
            "cost": forms.NumberInput(attrs={"class": "input w-full", "step": "0.01", "min": "0"}),
            "tags": forms.CheckboxSelectMultiple,
            "notes": forms.Textarea(attrs={"class": "textarea w-full", "rows": 2}),
            "receipt": forms.ClearableFileInput(
                attrs={"class": "file-input w-full", "accept": RECEIPT_ACCEPT}
            ),
        }


class PartPriceForm(forms.ModelForm):
    """The inline price editor on the parts table."""

    class Meta:
        model = Part
        fields = ["price"]


class VehicleBudgetForm(forms.ModelForm):
    """The budget field on the Build Budget card. "No budget" (or an empty field) clears it."""

    no_budget = forms.BooleanField(required=False)

    class Meta:
        model = Vehicle
        fields = ["budget"]

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("no_budget"):
            cleaned["budget"] = None
            self.errors.pop("budget", None)
        return cleaned
