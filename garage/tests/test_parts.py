from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

from garage.models import Part, Tag, Vehicle

User = get_user_model()


@pytest.fixture
def owner(db):
    return User.objects.create_user(username="wrxowner", password="brake-fluid-2026")


@pytest.fixture
def vehicle(owner):
    return Vehicle.objects.create(
        owner=owner, vin="1HGCM82693A004176", year=2003, make="HONDA", model="Accord"
    )


def test_new_part_is_always_saved_as_planned_with_its_tags(client, owner, vehicle):
    engine = Tag.objects.get(name="Engine")
    electrical = Tag.objects.get(name="Electrical")
    client.force_login(owner)

    response = client.post(
        reverse("garage:part_create", args=[vehicle.pk]),
        {
            "name": "Cold air intake",
            "price": "249.99",
            "date": "2026-12-01",
            "tags": [engine.pk, electrical.pk],
            "notes": "From Injen",
            "status": Part.Status.INSTALLED,  # sneaked in; must be ignored
        },
    )

    assert response.status_code == 302
    assert response.url == reverse("garage:vehicle_detail", args=[vehicle.pk])
    parts = list(Part.objects.filter(vehicle=vehicle))
    assert len(parts) == 1, "exactly one part should have been created"
    part = parts[0]
    assert part.name == "Cold air intake"
    assert part.price == Decimal("249.99")
    assert part.status == Part.Status.PLANNED
    assert set(part.tags.all()) == {engine, electrical}


def test_inline_price_edit_saves_valid_price_and_rejects_negative(client, owner, vehicle):
    part = Part.objects.create(vehicle=vehicle, name="Coilovers", price=Decimal("900.00"))
    client.force_login(owner)
    url = reverse("garage:part_price", args=[part.pk])

    response = client.post(url, {"price": "1049.50"}, headers={"HX-Request": "true"})

    assert response.status_code == 200
    html = response.content.decode()
    assert f'id="part-{part.pk}"' in html, "should return the re-rendered part row"
    assert "1049.50" in html
    part.refresh_from_db()
    assert part.price == Decimal("1049.50")

    response = client.post(url, {"price": "-5"}, headers={"HX-Request": "true"})

    assert response.status_code == 200
    html = response.content.decode()
    assert f'id="part-{part.pk}"' in html
    assert "Price cannot be negative." in html
    assert "1049.50" in html, "the row should still show the saved price"
    part.refresh_from_db()
    assert part.price == Decimal("1049.50")


def test_another_users_part_is_404_on_create_edit_price_and_delete(client, owner, vehicle):
    part = Part.objects.create(vehicle=vehicle, name="Turbo", price=Decimal("1500.00"))
    intruder = User.objects.create_user(username="intruder", password="brake-fluid-2026")
    client.force_login(intruder)
    new_part = {"name": "Sneaky part", "price": "1.00", "date": "2026-12-01"}
    requests = [
        ("get", reverse("garage:part_create", args=[vehicle.pk]), None),
        ("post", reverse("garage:part_create", args=[vehicle.pk]), new_part),
        ("get", reverse("garage:part_edit", args=[part.pk]), None),
        ("post", reverse("garage:part_edit", args=[part.pk]), new_part),
        ("post", reverse("garage:part_price", args=[part.pk]), {"price": "1.00"}),
        ("get", reverse("garage:part_delete", args=[part.pk]), None),
        ("post", reverse("garage:part_delete", args=[part.pk]), None),
    ]

    for method, url, data in requests:
        response = getattr(client, method)(url, data)
        assert response.status_code == 404, f"{method.upper()} {url} should be 404"

    assert list(Part.objects.all()) == [part], "no part may be created or deleted"
    part.refresh_from_db()
    assert part.name == "Turbo"
    assert part.price == Decimal("1500.00")


def test_seed_tags_exist(db):
    names = set(Tag.objects.values_list("name", flat=True))
    assert {"Engine", "Drivetrain", "Suspension", "Electrical", "Brakes", "Interior"} <= names


def test_part_forms_have_no_status_field():
    from garage.forms import PartForm, PartPriceForm

    assert "status" not in PartForm().fields
    assert "status" not in PartPriceForm().fields


def test_editing_a_part_changes_details_but_never_status(client, owner, vehicle):
    part = Part.objects.create(
        vehicle=vehicle, name="Intake", price=Decimal("200"), status=Part.Status.ORDERED
    )
    brakes = Tag.objects.get(name="Brakes")
    client.force_login(owner)

    response = client.post(
        reverse("garage:part_edit", args=[part.pk]),
        {
            "name": "Big brake kit",
            "price": "1200.00",
            "date": "2026-11-30",
            "tags": [brakes.pk],
            "status": Part.Status.INSTALLED,
        },
    )

    assert response.status_code == 302
    part.refresh_from_db()
    assert part.name == "Big brake kit"
    assert part.price == Decimal("1200.00")
    assert part.status == Part.Status.ORDERED
    assert list(part.tags.all()) == [brakes]


def test_invalid_new_part_shows_errors_and_saves_nothing(client, owner, vehicle):
    client.force_login(owner)

    response = client.post(
        reverse("garage:part_create", args=[vehicle.pk]),
        {"name": "", "price": "-10", "date": "2026-12-01"},
    )

    assert response.status_code == 200
    assert "Price cannot be negative." in response.content.decode()
    assert not Part.objects.exists()


def test_delete_needs_confirmation_and_get_never_deletes(client, owner, vehicle):
    part = Part.objects.create(vehicle=vehicle, name="Spoiler", price=Decimal("300"))
    client.force_login(owner)
    url = reverse("garage:part_delete", args=[part.pk])

    response = client.get(url)
    assert response.status_code == 200
    assert "Delete Spoiler?" in response.content.decode()
    assert Part.objects.filter(pk=part.pk).exists()

    response = client.post(url)
    assert response.status_code == 302
    assert not Part.objects.filter(pk=part.pk).exists()


def test_vehicle_page_lists_parts_in_status_order_with_badges(client, owner, vehicle):
    statuses = [
        Part.Status.NEEDS_REPLACEMENT,
        Part.Status.INSTALLED,
        Part.Status.PLANNED,
        Part.Status.ORDERED,
        Part.Status.PLANNED,
    ]
    for i, status in enumerate(statuses):
        Part.objects.create(vehicle=vehicle, name=f"Part {i}", price=Decimal("10"), status=status)
    other_vehicle = Vehicle.objects.create(
        owner=owner, vin="JF1GD29622G512345", year=2002, make="SUBARU", model="WRX"
    )
    Part.objects.create(vehicle=other_vehicle, name="Other car part", price=Decimal("10"))
    client.force_login(owner)

    response = client.get(reverse("garage:vehicle_detail", args=[vehicle.pk]))

    shown = [p.name for p in response.context["parts"]]
    assert shown == ["Part 2", "Part 4", "Part 3", "Part 1", "Part 0"]
    html = response.content.decode()
    for css in ("badge-info", "badge-warning", "badge-success", "badge-error"):
        assert css in html
    assert "Other car part" not in html


def test_status_badge_colors_are_distinct_per_status():
    classes = [Part(status=status).badge_class for status in Part.Status.values]
    assert len(set(classes)) == len(Part.Status.values)
