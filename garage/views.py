from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from .forms import VehicleForm
from .models import Vehicle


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
