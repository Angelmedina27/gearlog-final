from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from .forms import VIN_PATTERN, VehicleForm
from .models import Vehicle
from .vin import MANUAL_HINT, VinDecodeResult, decode_vin


def _get_vehicle(request, pk):
    """Look up a vehicle in the requesting user's garage; anyone else's is a 404."""
    return get_object_or_404(Vehicle, pk=pk, owner=request.user)


@login_required
def vehicle_list(request):
    vehicles = Vehicle.objects.filter(owner=request.user)
    return render(request, "garage/vehicle_list.html", {"vehicles": vehicles})


@login_required
@require_http_methods(["GET", "POST"])
def vehicle_create(request):
    form = VehicleForm(request.POST or None, owner=request.user)
    if request.method == "POST" and form.is_valid():
        vehicle = form.save()
        messages.success(request, f"Added {vehicle.display_name} to your garage.")
        return redirect("garage:vehicle_detail", pk=vehicle.pk)
    return render(request, "garage/vehicle_form.html", {"form": form, "vehicle": None})


@login_required
@require_http_methods(["POST"])
def vehicle_decode_vin(request):
    """HTMX: decode the posted VIN and return the vehicle form fields, filled in. Saves nothing."""
    vin = request.POST.get("vin", "").strip().upper()
    if VIN_PATTERN.fullmatch(vin):
        result = decode_vin(vin)
    else:
        result = VinDecodeResult(
            ok=False,
            error=f"Enter a 17-character VIN (no I, O or Q) to decode it. {MANUAL_HINT}",
        )

    # Keep whatever the user already typed, then lay the decoded values over it.
    form = VehicleForm(owner=request.user)
    initial = {name: request.POST[name] for name in form.fields if name in request.POST}
    initial["vin"] = vin
    initial.update(result.data)
    form = VehicleForm(initial=initial, owner=request.user)

    if result.ok:
        message = "VIN decoded. Check the details below and edit anything that looks wrong."
    else:
        message = result.error
    return render(
        request,
        "partials/vehicle_form_fields.html",
        {"form": form, "decode_ok": result.ok, "decode_message": message},
    )


@login_required
def vehicle_detail(request, pk):
    vehicle = _get_vehicle(request, pk)
    return render(request, "garage/vehicle_detail.html", {"vehicle": vehicle})


@login_required
@require_http_methods(["GET", "POST"])
def vehicle_edit(request, pk):
    vehicle = _get_vehicle(request, pk)
    form = VehicleForm(request.POST or None, instance=vehicle, owner=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f"Saved changes to {vehicle.display_name}.")
        return redirect("garage:vehicle_detail", pk=vehicle.pk)
    return render(request, "garage/vehicle_form.html", {"form": form, "vehicle": vehicle})


@login_required
@require_http_methods(["GET", "POST"])
def vehicle_delete(request, pk):
    vehicle = _get_vehicle(request, pk)
    if request.method == "POST":
        name = vehicle.display_name
        vehicle.delete()
        messages.success(request, f"Deleted {name}.")
        return redirect("garage:vehicle_list")
    return render(request, "garage/vehicle_confirm_delete.html", {"vehicle": vehicle})
