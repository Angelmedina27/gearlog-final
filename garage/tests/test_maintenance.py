from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

from garage.budget import budget_for
from garage.models import MaintenanceLog, Part, Tag, Vehicle

User = get_user_model()
S = Part.Status


@pytest.fixture
def owner(db):
    return User.objects.create_user(username="wrxowner", password="brake-fluid-2026")


@pytest.fixture
def vehicle(owner):
    vehicle = Vehicle.objects.create(
        owner=owner,
        vin="1HGCM82693A004176",
        year=2003,
        make="HONDA",
        model="Accord",
        budget=Decimal("1000.00"),
    )
    Part.objects.create(vehicle=vehicle, name="Intake", price=Decimal("700.00"), status=S.INSTALLED)
    Part.objects.create(vehicle=vehicle, name="Exhaust", price=Decimal("400.00"), status=S.ORDERED)
    Part.objects.create(vehicle=vehicle, name="Coilovers", price=Decimal("900.00"))
    return vehicle


def budget_figures(vehicle):
    b = budget_for(vehicle)
    return (b.budget, b.spent, b.committed, b.planned, b.available_now, b.after_plans)


def test_adding_editing_and_deleting_logs_never_changes_the_budget(client, owner, vehicle):
    client.force_login(owner)
    before = budget_figures(vehicle)
    engine = Tag.objects.get(name="Engine")

    client.post(
        reverse("garage:maintenance_create", args=[vehicle.pk]),
        {
            "service": "Brake fluid flush",
            "date": "2026-11-02",
            "mileage": "84210",
            "cost": "89.99",
            "tags": [engine.pk],
            "notes": "Done at Midtown Auto",
        },
    )
    logs = MaintenanceLog.objects.filter(vehicle=vehicle)
    assert logs.count() == 1, "the log was saved"
    log = logs.get()
    assert log.cost == Decimal("89.99")
    assert budget_figures(vehicle) == before

    client.post(
        reverse("garage:maintenance_edit", args=[log.pk]),
        {"service": "Brake fluid flush", "date": "2026-11-02", "mileage": "84210", "cost": "1500"},
    )
    log.refresh_from_db()
    assert log.cost == Decimal("1500.00")
    assert budget_figures(vehicle) == before

    client.post(reverse("garage:maintenance_delete", args=[log.pk]))
    assert not MaintenanceLog.objects.exists()
    assert budget_figures(vehicle) == before


def test_vehicle_page_shows_maintenance_total_and_total_vehicle_spend(client, owner, vehicle):
    # Build spent = Installed $700 + Needs Replacement $250 = $950 (Ordered/Planned excluded).
    Part.objects.create(
        vehicle=vehicle, name="Clutch", price=Decimal("250.00"), status=S.NEEDS_REPLACEMENT
    )
    MaintenanceLog.objects.create(
        vehicle=vehicle, service="Oil change", mileage=84000, cost=Decimal("89.99")
    )
    MaintenanceLog.objects.create(
        vehicle=vehicle, service="Tire rotation", mileage=84500, cost=Decimal("45.00")
    )
    other = Vehicle.objects.create(
        owner=owner, vin="JF1GD29662G513549", year=2002, make="SUBARU", model="Impreza"
    )
    MaintenanceLog.objects.create(
        vehicle=other, service="Timing belt", mileage=99000, cost=Decimal("600.00")
    )
    client.force_login(owner)

    response = client.get(reverse("garage:vehicle_detail", args=[vehicle.pk]))
    content = response.content.decode()

    assert "Maintenance total" in content
    assert "$134.99" in content, "maintenance total: $89.99 + $45.00 (other vehicle excluded)"
    assert "Total vehicle spend" in content
    assert "$1,084.99" in content, "Build spent $950.00 + Maintenance $134.99"


@pytest.fixture
def log(vehicle):
    return MaintenanceLog.objects.create(
        vehicle=vehicle, service="Oil change", mileage=84000, cost=Decimal("89.99")
    )


@pytest.fixture
def intruder(db):
    return User.objects.create_user(username="intruder", password="not-my-car-2026")


def test_another_users_logs_and_vehicle_return_404(client, intruder, vehicle, log):
    client.force_login(intruder)
    valid = {"service": "Hijack", "date": "2026-11-02", "mileage": "1", "cost": "1"}

    urls = [
        reverse("garage:maintenance_create", args=[vehicle.pk]),
        reverse("garage:maintenance_edit", args=[log.pk]),
        reverse("garage:maintenance_delete", args=[log.pk]),
    ]
    for url in urls:
        assert client.get(url).status_code == 404
        assert client.post(url, valid).status_code == 404

    log.refresh_from_db()
    assert log.service == "Oil change"
    assert MaintenanceLog.objects.count() == 1


def test_delete_needs_the_confirmation_page(client, owner, log):
    client.force_login(owner)
    url = reverse("garage:maintenance_delete", args=[log.pk])

    response = client.get(url)
    assert response.status_code == 200
    assert "Delete Oil change?" in response.content.decode()
    assert MaintenanceLog.objects.filter(pk=log.pk).exists(), "a GET never deletes"

    response = client.post(url)
    assert response.status_code == 302
    assert response.url.endswith("?maintenance=1#maintenance")
    assert not MaintenanceLog.objects.filter(pk=log.pk).exists()


def test_negative_cost_and_mileage_are_rejected(client, owner, vehicle):
    client.force_login(owner)
    response = client.post(
        reverse("garage:maintenance_create", args=[vehicle.pk]),
        {"service": "Oil change", "date": "2026-11-02", "mileage": "-5", "cost": "-10"},
    )

    assert response.status_code == 200
    content = response.content.decode()
    assert "Cost cannot be negative." in content
    assert not MaintenanceLog.objects.exists()


def test_maintenance_section_is_hidden_by_default_and_opened_by_toggle(client, owner, vehicle):
    client.force_login(owner)
    url = reverse("garage:vehicle_detail", args=[vehicle.pk])

    closed = client.get(url)
    assert closed.context["show_maintenance"] is False
    assert 'id="maintenance"' in closed.content.decode()

    opened = client.get(url, {"maintenance": "1"})
    assert opened.context["show_maintenance"] is True


def test_logs_are_listed_newest_first(client, owner, vehicle):
    for service, date in [("Old", "2025-01-01"), ("New", "2026-06-01"), ("Mid", "2025-08-01")]:
        MaintenanceLog.objects.create(
            vehicle=vehicle, service=service, date=date, mileage=1, cost=Decimal("1")
        )
    client.force_login(owner)

    response = client.get(reverse("garage:vehicle_detail", args=[vehicle.pk]))

    assert [log.service for log in response.context["maintenance_logs"]] == ["New", "Mid", "Old"]


def test_htmx_part_change_updates_total_vehicle_spend_out_of_band(client, owner, vehicle, log):
    client.force_login(owner)
    planned = vehicle.parts.get(name="Coilovers")

    response = client.post(
        reverse("garage:part_status", args=[planned.pk]),
        {"status": S.INSTALLED},
        HTTP_HX_REQUEST="true",
    )

    content = response.content.decode()
    assert 'id="total-vehicle-spend"' in content
    assert 'hx-swap-oob="true"' in content
    # Build spent $700 + $900 = $1,600, plus $89.99 maintenance.
    assert "$1,689.99" in content
