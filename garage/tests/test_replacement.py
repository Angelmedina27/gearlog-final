from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

from garage.budget import budget_for
from garage.models import Part, Tag, Vehicle

User = get_user_model()
S = Part.Status
HX = {"HX-Request": "true"}


@pytest.fixture
def owner(db):
    return User.objects.create_user(username="wrxowner", password="brake-fluid-2026")


@pytest.fixture
def vehicle(owner):
    return Vehicle.objects.create(
        owner=owner, vin="1HGCM82693A004176", year=2003, make="HONDA", model="Accord"
    )


@pytest.fixture
def failed_part(vehicle):
    part = Part.objects.create(
        vehicle=vehicle,
        name="Clutch kit",
        price=Decimal("450.00"),
        status=S.NEEDS_REPLACEMENT,
        notes="Slipping in 4th",
    )
    part.tags.set(Tag.objects.filter(name__in=["Drivetrain", "Engine"]))
    return part


def test_create_replacement_makes_one_linked_planned_part(client, owner, failed_part):
    client.force_login(owner)

    client.post(reverse("garage:part_replacement", args=[failed_part.pk]))

    replacements = Part.objects.filter(replaces=failed_part)
    assert replacements.count() == 1
    replacement = replacements.get()
    assert replacement.vehicle == failed_part.vehicle
    assert replacement.status == S.PLANNED
    assert replacement.name == "Clutch kit"
    assert replacement.price == Decimal("450.00")
    assert set(replacement.tags.values_list("name", flat=True)) == {"Drivetrain", "Engine"}

    failed_part.refresh_from_db()
    assert failed_part.status == S.NEEDS_REPLACEMENT, "the original keeps its status"
    assert Part.objects.count() == 2


@pytest.mark.parametrize("status", [S.PLANNED, S.ORDERED, S.INSTALLED])
def test_replacement_is_created_only_once_and_only_for_needs_replacement(
    client, owner, vehicle, failed_part, status
):
    client.force_login(owner)
    url = reverse("garage:part_replacement", args=[failed_part.pk])

    client.post(url)
    client.post(url)  # double-click or stale page

    assert Part.objects.filter(replaces=failed_part).count() == 1

    healthy = Part.objects.create(
        vehicle=vehicle, name="Coilovers", price=Decimal("900.00"), status=status
    )
    client.post(reverse("garage:part_replacement", args=[healthy.pk]))

    assert not Part.objects.filter(replaces=healthy).exists()


def test_deleting_the_original_keeps_the_replacement_and_clears_its_link(
    client, owner, failed_part
):
    replacement = failed_part.create_replacement()
    client.force_login(owner)

    client.post(reverse("garage:part_delete", args=[failed_part.pk]))

    assert not Part.objects.filter(pk=failed_part.pk).exists()
    assert Part.objects.filter(pk=replacement.pk).exists(), "the replacement must survive"
    replacement.refresh_from_db()
    assert replacement.replaces is None


def detail(client, vehicle):
    return client.get(reverse("garage:vehicle_detail", args=[vehicle.pk])).content.decode()


def test_button_shows_only_on_needs_replacement_parts_without_a_replacement(
    client, owner, vehicle, failed_part
):
    Part.objects.create(vehicle=vehicle, name="Coilovers", price=Decimal("900.00"))
    client.force_login(owner)
    url = reverse("garage:part_replacement", args=[failed_part.pk])

    body = detail(client, vehicle)
    assert body.count("Create replacement") == 1
    assert f'action="{url}"' in body

    failed_part.create_replacement()
    body = detail(client, vehicle)
    assert "Create replacement" not in body


def test_replacement_row_shows_what_it_replaces(client, owner, vehicle, failed_part):
    replacement = failed_part.create_replacement()
    client.force_login(owner)

    body = detail(client, vehicle)

    assert f"replaces #{failed_part.pk} Clutch kit" in body
    assert f"Replacement: #{replacement.pk}" in body


def test_htmx_create_returns_build_section_with_replacement_in_planned(
    client, owner, vehicle, failed_part
):
    vehicle.budget = Decimal("1000.00")
    vehicle.save()
    client.force_login(owner)

    response = client.post(reverse("garage:part_replacement", args=[failed_part.pk]), headers=HX)

    assert response.status_code == 200
    body = response.content.decode()
    assert 'id="build-section"' in body
    replacement = Part.objects.get(replaces=failed_part)
    assert f'id="part-{replacement.pk}"' in body

    budget = budget_for(vehicle)
    assert budget.spent == Decimal("450.00"), "the failed original still counts as Spent"
    assert budget.planned == Decimal("450.00"), "the replacement is on the wishlist"
    assert budget.committed == Decimal("0.00")


def test_htmx_refused_replacement_shows_error_on_the_row(client, owner, failed_part):
    failed_part.create_replacement()
    client.force_login(owner)

    response = client.post(reverse("garage:part_replacement", args=[failed_part.pk]), headers=HX)

    assert response.status_code == 200
    assert "This part already has a replacement." in response.content.decode()
    assert Part.objects.filter(replaces=failed_part).count() == 1


def test_get_is_not_allowed(client, owner, failed_part):
    client.force_login(owner)

    response = client.get(reverse("garage:part_replacement", args=[failed_part.pk]))

    assert response.status_code == 405
    assert not Part.objects.filter(replaces=failed_part).exists()


def test_another_users_part_is_a_404(client, failed_part):
    intruder = User.objects.create_user(username="intruder", password="not-my-car-2026")
    client.force_login(intruder)

    response = client.post(reverse("garage:part_replacement", args=[failed_part.pk]))

    assert response.status_code == 404
    assert not Part.objects.filter(replaces=failed_part).exists()


def test_anonymous_is_sent_to_login(client, failed_part):
    response = client.post(reverse("garage:part_replacement", args=[failed_part.pk]))

    assert response.status_code == 302
    assert reverse("accounts:login") in response.url
    assert not Part.objects.filter(replaces=failed_part).exists()
