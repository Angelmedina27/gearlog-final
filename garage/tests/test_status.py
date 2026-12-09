import html
import re
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.urls import reverse

from garage.models import Part, Vehicle

User = get_user_model()

S = Part.Status
ALLOWED = {
    (S.PLANNED, S.ORDERED),
    (S.PLANNED, S.INSTALLED),
    (S.ORDERED, S.INSTALLED),
    (S.ORDERED, S.PLANNED),
    (S.INSTALLED, S.NEEDS_REPLACEMENT),
    (S.NEEDS_REPLACEMENT, S.INSTALLED),
}
ALL_PAIRS = [(a, b) for a in S.values for b in S.values if a != b]


@pytest.fixture
def owner(db):
    return User.objects.create_user(username="wrxowner", password="brake-fluid-2026")


@pytest.fixture
def vehicle(owner):
    return Vehicle.objects.create(
        owner=owner, vin="1HGCM82693A004176", year=2003, make="HONDA", model="Accord"
    )


@pytest.mark.parametrize(("current", "target"), ALL_PAIRS)
def test_change_status_follows_the_transition_table(vehicle, current, target):
    part = Part.objects.create(
        vehicle=vehicle, name="Coilovers", price=Decimal("900.00"), status=current
    )

    if (current, target) in ALLOWED:
        part.change_status(target)
        part.refresh_from_db()
        assert part.status == target
    else:
        with pytest.raises(ValidationError):
            part.change_status(target)
        part.refresh_from_db()
        assert part.status == current, "a rejected change must not be saved"


def test_change_status_rejects_unknown_status(vehicle):
    part = Part.objects.create(vehicle=vehicle, name="Turbo", price=Decimal("1500.00"))

    with pytest.raises(ValidationError):
        part.change_status("scrapped")
    part.refresh_from_db()
    assert part.status == S.PLANNED


def test_disallowed_status_post_shows_error_and_leaves_part_unchanged(client, owner, vehicle):
    # e.g. a stale page still offers "Order", but the part was installed meanwhile.
    part = Part.objects.create(
        vehicle=vehicle, name="Coilovers", price=Decimal("900.00"), status=S.INSTALLED
    )
    client.force_login(owner)

    response = client.post(
        reverse("garage:part_status", args=[part.pk]),
        {"status": S.ORDERED},
        headers={"HX-Request": "true"},
    )

    assert response.status_code == 200
    html = response.content.decode()
    assert f'id="part-{part.pk}"' in html, "should return the re-rendered part row"
    assert "can&#x27;t go from Installed to Ordered" in html
    part.refresh_from_db()
    assert part.status == S.INSTALLED


EXPECTED_BUTTONS = {
    S.PLANNED: {(S.ORDERED, "Order"), (S.INSTALLED, "Install (bought in-store)")},
    S.ORDERED: {(S.INSTALLED, "Install"), (S.PLANNED, "Cancel order")},
    S.INSTALLED: {(S.NEEDS_REPLACEMENT, "Flag: needs replacement")},
    S.NEEDS_REPLACEMENT: {(S.INSTALLED, "Resolve")},
}
ROW_RE = re.compile(r'<tr id="part-(\d+)">(.*?)</tr>', re.DOTALL)
STATUS_BUTTON_RE = re.compile(
    r'<button[^>]*\bname="status"[^>]*\bvalue="([^"]+)"[^>]*>\s*(.*?)\s*</button>', re.DOTALL
)


def test_each_row_shows_exactly_the_allowed_status_buttons(client, owner, vehicle):
    parts = {
        status: Part.objects.create(
            vehicle=vehicle, name=f"Part {status}", price=Decimal("100.00"), status=status
        )
        for status in S.values
    }
    client.force_login(owner)

    response = client.get(reverse("garage:vehicle_detail", args=[vehicle.pk]))

    assert response.status_code == 200
    rows = {int(pk): body for pk, body in ROW_RE.findall(response.content.decode())}
    for status, part in parts.items():
        buttons = {
            (value, html.unescape(label))
            for value, label in STATUS_BUTTON_RE.findall(rows[part.pk])
        }
        assert buttons == EXPECTED_BUTTONS[status], f"wrong buttons for a {status} part"


def test_allowed_status_post_saves_and_returns_row_with_new_badge_and_buttons(
    client, owner, vehicle
):
    part = Part.objects.create(vehicle=vehicle, name="Coilovers", price=Decimal("900.00"))
    client.force_login(owner)

    response = client.post(
        reverse("garage:part_status", args=[part.pk]),
        {"status": S.ORDERED},
        headers={"HX-Request": "true"},
    )

    assert response.status_code == 200
    body = response.content.decode()
    assert f'id="part-{part.pk}"' in body
    assert ">Ordered</span>" in body
    assert {value for value, _ in STATUS_BUTTON_RE.findall(body)} == {S.INSTALLED, S.PLANNED}
    part.refresh_from_db()
    assert part.status == S.ORDERED


def test_status_post_without_htmx_redirects_with_message(client, owner, vehicle):
    part = Part.objects.create(vehicle=vehicle, name="Coilovers", price=Decimal("900.00"))
    client.force_login(owner)
    url = reverse("garage:part_status", args=[part.pk])
    detail = reverse("garage:vehicle_detail", args=[vehicle.pk])

    response = client.post(url, {"status": S.INSTALLED}, follow=True)
    assert response.redirect_chain == [(detail, 302)]
    assert "Coilovers is now Installed." in response.content.decode()

    response = client.post(url, {"status": S.PLANNED}, follow=True)
    assert "can&#x27;t go from Installed to Planned" in response.content.decode()
    part.refresh_from_db()
    assert part.status == S.INSTALLED


def test_status_change_requires_post(client, owner, vehicle):
    part = Part.objects.create(vehicle=vehicle, name="Coilovers", price=Decimal("900.00"))
    client.force_login(owner)

    response = client.get(reverse("garage:part_status", args=[part.pk]))

    assert response.status_code == 405
    part.refresh_from_db()
    assert part.status == S.PLANNED


def test_status_change_on_another_users_part_is_404(client, vehicle):
    part = Part.objects.create(vehicle=vehicle, name="Coilovers", price=Decimal("900.00"))
    intruder = User.objects.create_user(username="intruder", password="brake-fluid-2026")
    client.force_login(intruder)

    response = client.post(
        reverse("garage:part_status", args=[part.pk]),
        {"status": S.ORDERED},
        headers={"HX-Request": "true"},
    )

    assert response.status_code == 404
    part.refresh_from_db()
    assert part.status == S.PLANNED


def test_status_change_requires_login(client, vehicle):
    part = Part.objects.create(vehicle=vehicle, name="Coilovers", price=Decimal("900.00"))

    response = client.post(reverse("garage:part_status", args=[part.pk]), {"status": S.ORDERED})

    assert response.status_code == 302
    assert reverse("accounts:login") in response.url
    part.refresh_from_db()
    assert part.status == S.PLANNED
