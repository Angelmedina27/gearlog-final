from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

from garage.forms import VehicleForm
from garage.models import Vehicle

User = get_user_model()

VALID_VIN = "1HGCM82693A004176"


def vehicle_data(**overrides):
    data = {"vin": VALID_VIN, "year": 2003, "make": "HONDA", "model": "Accord"}
    data.update(overrides)
    return data


@pytest.fixture
def owner(db):
    return User.objects.create_user(username="wrxowner", password="brake-fluid-2026")


def test_vin_must_be_17_legal_characters_and_is_stored_uppercase(owner):
    bad_vins = [
        "1HGCM82693A00417",  # 16 characters
        "1HGCM82693A004I76",  # contains I
        "1HGCM82693A004O76",  # contains O
        "1HGCM82693A004Q76",  # contains Q
        "1HGCM82693A00417!",  # punctuation
    ]
    for bad_vin in bad_vins:
        form = VehicleForm(data=vehicle_data(vin=bad_vin), owner=owner)
        assert not form.is_valid(), f"{bad_vin!r} should be rejected"
        assert "vin" in form.errors

    form = VehicleForm(data=vehicle_data(vin=VALID_VIN.lower()), owner=owner)
    assert form.is_valid(), form.errors
    assert form.save().vin == VALID_VIN


def test_duplicate_vin_is_a_form_error_in_same_garage_but_allowed_for_another_user(owner):
    VehicleForm(data=vehicle_data(), owner=owner).save()

    duplicate = VehicleForm(data=vehicle_data(vin=VALID_VIN.lower()), owner=owner)
    assert not duplicate.is_valid()
    assert "already in your garage" in " ".join(duplicate.errors["vin"])

    new_owner = User.objects.create_user(username="secondowner", password="brake-fluid-2026")
    other_garage = VehicleForm(data=vehicle_data(), owner=new_owner)
    assert other_garage.is_valid(), other_garage.errors
    assert other_garage.save().owner == new_owner


def test_another_users_vehicle_is_404_on_detail_edit_and_delete(client, owner):
    vehicle = VehicleForm(data=vehicle_data(), owner=owner).save()
    intruder = User.objects.create_user(username="intruder", password="brake-fluid-2026")
    client.force_login(intruder)

    for name in ("garage:vehicle_detail", "garage:vehicle_edit", "garage:vehicle_delete"):
        url = reverse(name, args=[vehicle.pk])
        assert client.get(url).status_code == 404, f"GET {name}"
        assert client.post(url, vehicle_data(make="STOLEN")).status_code == 404, f"POST {name}"

    vehicle.refresh_from_db()
    assert vehicle.make == "HONDA"


@pytest.fixture
def logged_in(client, owner):
    client.force_login(owner)
    return client


def test_create_vehicle_through_the_page(logged_in, owner):
    response = logged_in.post(
        reverse("garage:vehicle_create"),
        vehicle_data(vin=VALID_VIN.lower(), nickname="Daily", budget="1000.00"),
    )

    vehicle = Vehicle.objects.get(owner=owner)
    assert response.status_code == 302
    assert response.url == reverse("garage:vehicle_detail", args=[vehicle.pk])
    assert vehicle.vin == VALID_VIN
    assert vehicle.budget == Decimal("1000.00")


def test_create_page_shows_vin_error_instead_of_crashing_on_duplicate(logged_in, owner):
    VehicleForm(data=vehicle_data(), owner=owner).save()

    response = logged_in.post(reverse("garage:vehicle_create"), vehicle_data())

    assert response.status_code == 200
    assert "already in your garage" in response.content.decode()
    assert Vehicle.objects.filter(owner=owner).count() == 1


def test_budget_is_optional_and_cannot_be_negative(owner):
    no_budget = VehicleForm(data=vehicle_data(), owner=owner)
    assert no_budget.is_valid(), no_budget.errors
    assert no_budget.save().budget is None

    negative = VehicleForm(data=vehicle_data(vin="2HGCM82693A004176", budget="-1"), owner=owner)
    assert not negative.is_valid()
    assert "budget" in negative.errors


def test_list_shows_only_my_vehicles(logged_in, owner):
    VehicleForm(data=vehicle_data(nickname="Mine"), owner=owner).save()
    other = User.objects.create_user(username="other", password="brake-fluid-2026")
    VehicleForm(data=vehicle_data(nickname="Theirs"), owner=other).save()

    page = logged_in.get(reverse("garage:vehicle_list")).content.decode()

    assert "Mine" in page
    assert "Theirs" not in page


def test_edit_keeps_own_vin_without_duplicate_error(logged_in, owner):
    vehicle = VehicleForm(data=vehicle_data(), owner=owner).save()

    response = logged_in.post(
        reverse("garage:vehicle_edit", args=[vehicle.pk]), vehicle_data(model="Accord EX")
    )

    assert response.status_code == 302
    vehicle.refresh_from_db()
    assert vehicle.model == "Accord EX"


def test_delete_needs_post_from_confirmation_page(logged_in, owner):
    vehicle = VehicleForm(data=vehicle_data(), owner=owner).save()
    url = reverse("garage:vehicle_delete", args=[vehicle.pk])

    confirm = logged_in.get(url)
    assert confirm.status_code == 200
    assert "Yes, delete it" in confirm.content.decode()
    assert Vehicle.objects.filter(pk=vehicle.pk).exists()

    response = logged_in.post(url)
    assert response.status_code == 302
    assert response.url == reverse("garage:vehicle_list")
    assert not Vehicle.objects.filter(pk=vehicle.pk).exists()


@pytest.mark.parametrize(
    "name, args",
    [
        ("garage:vehicle_create", []),
        ("garage:vehicle_detail", [1]),
        ("garage:vehicle_edit", [1]),
        ("garage:vehicle_delete", [1]),
    ],
)
def test_vehicle_pages_require_login(client, name, args):
    response = client.get(reverse(name, args=args))

    assert response.status_code == 302
    assert response.url.startswith(reverse("accounts:login"))
