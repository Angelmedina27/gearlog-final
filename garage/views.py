from pathlib import Path

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.cache import patch_vary_headers
from django.views.decorators.http import require_http_methods

from .budget import budget_for, maintenance_total
from .forms import (
    VIN_PATTERN,
    MaintenanceLogForm,
    PartForm,
    PartPriceForm,
    VehicleBudgetForm,
    VehicleForm,
)
from .history import SORTS, build_history
from .models import MaintenanceLog, Part, Tag, Vehicle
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


def _build_context(vehicle, budget_form=None, no_budget_checked=None, **extra):
    """Context for partials/build_section.html: the budget panel and parts table together."""
    if no_budget_checked is None:
        no_budget_checked = vehicle.budget is None
    budget = budget_for(vehicle)
    maintenance = maintenance_total(vehicle)
    return {
        "vehicle": vehicle,
        "budget": budget,
        "maintenance_total": maintenance,
        "total_vehicle_spend": budget.spent + maintenance,
        "budget_form": budget_form or VehicleBudgetForm(instance=vehicle),
        "no_budget_checked": no_budget_checked,
        "parts": vehicle.parts.in_status_order()
        .select_related("replaces")
        .prefetch_related("tags", "replacements"),
        **extra,
    }


@login_required
def vehicle_detail(request, pk):
    vehicle = _get_vehicle(request, pk)
    context = _build_context(
        vehicle,
        part_form=PartForm(),
        maintenance_logs=vehicle.maintenance_logs.prefetch_related("tags"),
        maintenance_form=MaintenanceLogForm(),
        show_maintenance=request.GET.get("maintenance") == "1",
    )
    return render(request, "garage/vehicle_detail.html", context)


def _render_build_section(request, context):
    """HTMX response: the budget panel and parts table, plus the out-of-band
    "Total vehicle spend" line (it depends on Build spent, but lives in the maintenance card)."""
    return render(request, "partials/build_section.html", {**context, "swap_oob": True})


@login_required
@require_http_methods(["POST"])
def vehicle_budget(request, pk):
    """Set or clear the build budget; HTMX gets the re-rendered budget panel and parts table."""
    vehicle = _get_vehicle(request, pk)
    form = VehicleBudgetForm(request.POST, instance=vehicle)
    if form.is_valid():
        form.save()
        form = None
    else:
        vehicle = _get_vehicle(request, pk)  # validation may have touched the in-memory budget

    if not request.headers.get("HX-Request"):
        if form is not None:
            messages.error(request, f"Budget: {form.errors['budget'][0]}")
        return redirect("garage:vehicle_detail", pk=vehicle.pk)
    # Unticking "No budget" with the field still empty leaves it unticked, ready for a value.
    no_budget_checked = vehicle.budget is None and "no_budget" in request.POST
    context = _build_context(vehicle, form, no_budget_checked=no_budget_checked)
    return _render_build_section(request, context)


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
    parts = vehicle.parts.all()
    logs = vehicle.maintenance_logs.all()
    counts = {
        "parts": parts.count(),
        "logs": logs.count(),
        "receipts": parts.exclude(receipt="").count() + logs.exclude(receipt="").count(),
    }
    return render(
        request, "garage/vehicle_confirm_delete.html", {"vehicle": vehicle, "counts": counts}
    )


def _get_part(request, pk):
    """Look up a part on one of the requesting user's vehicles; anyone else's is a 404."""
    return get_object_or_404(Part, pk=pk, vehicle__owner=request.user)


@login_required
@require_http_methods(["GET", "POST"])
def part_create(request, pk):
    vehicle = _get_vehicle(request, pk)
    form = PartForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        part = form.save(commit=False)
        part.vehicle = vehicle
        part.status = Part.Status.PLANNED
        part.save()
        form.save_m2m()
        messages.success(request, f"Added {part.name} as Planned.")
        return redirect("garage:vehicle_detail", pk=vehicle.pk)
    return render(
        request, "garage/part_form.html", {"form": form, "vehicle": vehicle, "part": None}
    )


@login_required
@require_http_methods(["GET", "POST"])
def part_edit(request, pk):
    part = _get_part(request, pk)
    form = PartForm(request.POST or None, request.FILES or None, instance=part)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f"Saved changes to {part.name}.")
        return redirect("garage:vehicle_detail", pk=part.vehicle_id)
    return render(
        request, "garage/part_form.html", {"form": form, "vehicle": part.vehicle, "part": part}
    )


@login_required
@require_http_methods(["GET", "POST"])
def part_delete(request, pk):
    part = _get_part(request, pk)
    if request.method == "POST":
        name, vehicle_pk = part.name, part.vehicle_id
        part.delete()
        messages.success(request, f"Deleted {name}.")
        return redirect("garage:vehicle_detail", pk=vehicle_pk)
    return render(request, "garage/part_confirm_delete.html", {"part": part})


@login_required
@require_http_methods(["POST"])
def part_price(request, pk):
    """HTMX: save an inline price edit; return the re-rendered budget panel and parts table."""
    part = _get_part(request, pk)
    form = PartPriceForm(request.POST, instance=part)
    price_error = None
    if form.is_valid():
        part = form.save()
    else:
        price_error = form.errors["price"][0]
        # Validation already wrote the rejected value onto the in-memory part; reload it.
        part = _get_part(request, pk)

    if not request.headers.get("HX-Request"):
        if price_error:
            messages.error(request, f"{part.name}: {price_error}")
        return redirect("garage:vehicle_detail", pk=part.vehicle_id)
    context = _build_context(part.vehicle, price_error=price_error, error_part_id=part.pk)
    return _render_build_section(request, context)


@login_required
@require_http_methods(["POST"])
def part_status(request, pk):
    """HTMX: apply a status transition; return the re-rendered budget panel and parts table.

    Disallowed transitions (e.g. from a stale page) are rejected by change_status() and
    reported on the row; the part is left unchanged.
    """
    part = _get_part(request, pk)
    status_error = None
    try:
        part.change_status(request.POST.get("status", ""))
    except ValidationError as exc:
        status_error = exc.messages[0]

    if not request.headers.get("HX-Request"):
        if status_error:
            messages.error(request, f"{part.name}: {status_error}")
        else:
            messages.success(request, f"{part.name} is now {part.get_status_display()}.")
        return redirect("garage:vehicle_detail", pk=part.vehicle_id)
    context = _build_context(part.vehicle, status_error=status_error, error_part_id=part.pk)
    return _render_build_section(request, context)


@login_required
@require_http_methods(["POST"])
def part_replacement(request, pk):
    """HTMX: create a linked Planned replacement for a Needs Replacement part.

    Returns the re-rendered budget panel and parts table. A refused request (wrong status,
    or a replacement already exists, e.g. from a stale page) is reported on the row.
    """
    part = _get_part(request, pk)
    replacement_error = None
    try:
        replacement = part.create_replacement()
    except ValidationError as exc:
        replacement_error = exc.messages[0]

    if not request.headers.get("HX-Request"):
        if replacement_error:
            messages.error(request, f"{part.name}: {replacement_error}")
        else:
            messages.success(request, f"Added {replacement.name} as a Planned replacement.")
        return redirect("garage:vehicle_detail", pk=part.vehicle_id)
    context = _build_context(
        part.vehicle, replacement_error=replacement_error, error_part_id=part.pk
    )
    return _render_build_section(request, context)


# --- Routine maintenance (never part of the build budget) ---


def _get_log(request, pk):
    """Look up a maintenance log on one of the user's vehicles; anyone else's is a 404."""
    return get_object_or_404(MaintenanceLog, pk=pk, vehicle__owner=request.user)


def _maintenance_redirect(vehicle_pk):
    """Back to the vehicle page with the maintenance section open."""
    url = reverse("garage:vehicle_detail", args=[vehicle_pk])
    return redirect(f"{url}?maintenance=1#maintenance")


@login_required
@require_http_methods(["GET", "POST"])
def maintenance_create(request, pk):
    vehicle = _get_vehicle(request, pk)
    form = MaintenanceLogForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        log = form.save(commit=False)
        log.vehicle = vehicle
        log.save()
        form.save_m2m()
        messages.success(request, f"Logged {log.service}.")
        return _maintenance_redirect(vehicle.pk)
    return render(
        request, "garage/maintenance_form.html", {"form": form, "vehicle": vehicle, "log": None}
    )


@login_required
@require_http_methods(["GET", "POST"])
def maintenance_edit(request, pk):
    log = _get_log(request, pk)
    form = MaintenanceLogForm(request.POST or None, request.FILES or None, instance=log)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f"Saved changes to {log.service}.")
        return _maintenance_redirect(log.vehicle_id)
    return render(
        request, "garage/maintenance_form.html", {"form": form, "vehicle": log.vehicle, "log": log}
    )


@login_required
@require_http_methods(["GET", "POST"])
def maintenance_delete(request, pk):
    log = _get_log(request, pk)
    if request.method == "POST":
        service, vehicle_pk = log.service, log.vehicle_id
        log.delete()
        messages.success(request, f"Deleted {service}.")
        return _maintenance_redirect(vehicle_pk)
    return render(request, "garage/maintenance_confirm_delete.html", {"log": log})


# --- Receipts: served only through these ownership-checked views ---


def _serve_receipt(request, record):
    """Stream a record's receipt. No receipt (or a missing file) is a 404, like a stranger's."""
    if not record.receipt:
        raise Http404("No receipt.")
    try:
        file = record.receipt.open("rb")
    except FileNotFoundError as exc:
        raise Http404("No receipt.") from exc
    response = FileResponse(
        file,
        as_attachment=request.GET.get("download") == "1",
        filename=Path(record.receipt.name).name,
    )
    response["X-Content-Type-Options"] = "nosniff"
    return response


@login_required
@require_http_methods(["GET"])
def part_receipt(request, pk):
    return _serve_receipt(request, _get_part(request, pk))


@login_required
@require_http_methods(["GET"])
def maintenance_receipt(request, pk):
    return _serve_receipt(request, _get_log(request, pk))


# --- History: every part and service record across the garage ---


@login_required
@require_http_methods(["GET"])
def history(request):
    """The whole garage in one filterable table. HTMX requests get just the results region;
    loading the same URL directly (or a back-button history restore) gets the full page."""
    result = build_history(request.user, request.GET)
    context = {
        "result": result,
        "filters": result.filters,
        "records": result.page.object_list,
        "page_obj": result.page,
        "result_count": result.count,
        "result_total": result.total,
        "all_tags": Tag.objects.all(),
        "statuses": Part.Status.choices,
        "sorts": SORTS,
        "page_range": result.page.paginator.get_elided_page_range(
            result.page.number, on_each_side=2, on_ends=1
        ),
    }
    partial = request.headers.get("HX-Request") and not request.headers.get(
        "HX-History-Restore-Request"
    )
    template = "partials/history_results.html" if partial else "garage/history.html"
    response = render(request, template, context)
    patch_vary_headers(response, ["HX-Request"])
    return response
