import re

from django import forms

from .models import Vehicle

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
