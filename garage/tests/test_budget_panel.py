"""The Build Budget card on the vehicle page and its HTMX re-renders."""

from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

from garage.budget import BudgetSummary, budget_for
from garage.models import Part, Vehicle

User = get_user_model()
S = Part.Status
HX = {"HX-Request": "true"}


@pytest.fixture
def owner(db):
    return User.objects.create_user(username="wrxowner", password="brake-fluid-2026")


@pytest.fixture
def vehicle(owner):
    return Vehicle.objects.create(
        owner=owner,
        vin="1HGCM82693A004176",
        year=2003,
        make="HONDA",
        model="Accord",
        budget=Decimal("1000.00"),
    )


def page(client, vehicle):
    return client.get(reverse("garage:vehicle_detail", args=[vehicle.pk])).content.decode()


def test_vehicle_page_shows_budget_figures_formula_and_alert(client, owner, vehicle):
    Part.objects.create(
        vehicle=vehicle, name="Exhaust", price=Decimal("700.00"), status=S.INSTALLED
    )
    Part.objects.create(vehicle=vehicle, name="Intake", price=Decimal("400.00"))
    client.force_login(owner)

    body = page(client, vehicle)

    assert 'id="budget-panel"' in body
    assert "Available now" in body and "After plans" in body
    assert "Available now = Budget $1,000.00 − Spent $700.00 − Committed $0.00 = $300.00." in body
    assert "After plans = Available now $300.00 − Planned $400.00 = −$100.00." in body
    assert "alert-warning" in body
    assert "planned parts would put you $100.00 over" in body


def test_vehicle_without_budget_shows_totals_only_and_never_warns(client, owner, vehicle):
    vehicle.budget = None
    vehicle.save()
    Part.objects.create(vehicle=vehicle, name="Turbo", price=Decimal("5000.00"), status=S.ORDERED)
    client.force_login(owner)

    body = page(client, vehicle)

    assert "Committed" in body and "$5,000.00" in body
    assert "Available now" not in body
    assert "After plans" not in body
    assert 'role="alert" class="alert' not in body
    assert "No budget set: GearLog only reports totals, never warns." in body
    assert "hx-confirm" not in body


def test_status_change_rerenders_budget_panel_with_parts_table(client, owner, vehicle):
    Part.objects.create(
        vehicle=vehicle, name="Exhaust", price=Decimal("700.00"), status=S.INSTALLED
    )
    intake = Part.objects.create(vehicle=vehicle, name="Intake", price=Decimal("400.00"))
    client.force_login(owner)

    response = client.post(
        reverse("garage:part_status", args=[intake.pk]), {"status": S.ORDERED}, headers=HX
    )

    body = response.content.decode()
    assert body.lstrip().startswith('<div id="build-section">')
    assert 'id="budget-panel"' in body and f'id="part-{intake.pk}"' in body
    assert "− Committed $400.00 = −$100.00." in body
    assert "Over budget by $100.00." in body


def test_price_edit_on_installed_part_updates_spent_in_the_same_response(client, owner, vehicle):
    exhaust = Part.objects.create(
        vehicle=vehicle, name="Exhaust", price=Decimal("700.00"), status=S.INSTALLED
    )
    client.force_login(owner)

    response = client.post(
        reverse("garage:part_price", args=[exhaust.pk]), {"price": "650"}, headers=HX
    )

    body = response.content.decode()
    assert 'id="budget-panel"' in body
    assert "− Spent $650.00 − Committed $0.00 = $350.00." in body


def test_errors_show_only_on_the_part_they_belong_to(client, owner, vehicle):
    a = Part.objects.create(vehicle=vehicle, name="A", price=Decimal("10.00"))
    b = Part.objects.create(vehicle=vehicle, name="B", price=Decimal("10.00"))
    client.force_login(owner)

    response = client.post(reverse("garage:part_price", args=[b.pk]), {"price": "-1"}, headers=HX)

    body = response.content.decode()
    assert body.count("Price cannot be negative.") == 1
    row_b = body[body.index(f'id="part-{b.pk}"') :]
    assert "Price cannot be negative." in row_b.split("</tr>")[0]
    assert f'id="part-{a.pk}"' in body


def test_budget_form_sets_and_clears_the_budget(client, owner, vehicle):
    client.force_login(owner)
    url = reverse("garage:vehicle_budget", args=[vehicle.pk])

    response = client.post(url, {"budget": "2500"}, headers=HX)
    assert response.status_code == 200
    assert "Budget $2,500.00" in response.content.decode()
    vehicle.refresh_from_db()
    assert vehicle.budget == Decimal("2500.00")

    # "No budget" wins even if a value is still in the field.
    response = client.post(url, {"budget": "2500", "no_budget": "on"}, headers=HX)
    assert "No budget set" in response.content.decode()
    vehicle.refresh_from_db()
    assert vehicle.budget is None


def test_unticking_no_budget_with_empty_field_leaves_box_unticked(client, owner, vehicle):
    vehicle.budget = None
    vehicle.save()
    client.force_login(owner)

    response = client.post(
        reverse("garage:vehicle_budget", args=[vehicle.pk]), {"budget": ""}, headers=HX
    )

    body = response.content.decode()
    checkbox = body[body.index('name="no_budget"') :].split(">")[0]
    assert "checked" not in checkbox
    vehicle.refresh_from_db()
    assert vehicle.budget is None


def test_negative_budget_is_rejected_and_not_saved(client, owner, vehicle):
    client.force_login(owner)

    response = client.post(
        reverse("garage:vehicle_budget", args=[vehicle.pk]), {"budget": "-5"}, headers=HX
    )

    assert response.status_code == 200
    assert "Ensure this value is greater than or equal to 0." in response.content.decode()
    vehicle.refresh_from_db()
    assert vehicle.budget == Decimal("1000.00")


def test_budget_form_without_htmx_redirects_to_vehicle(client, owner, vehicle):
    client.force_login(owner)

    response = client.post(reverse("garage:vehicle_budget", args=[vehicle.pk]), {"budget": "50"})

    assert response.status_code == 302
    assert response.url == reverse("garage:vehicle_detail", args=[vehicle.pk])
    vehicle.refresh_from_db()
    assert vehicle.budget == Decimal("50.00")


def test_budget_view_is_owner_only_post_only_and_needs_login(client, owner, vehicle):
    url = reverse("garage:vehicle_budget", args=[vehicle.pk])

    response = client.post(url, {"budget": "1"})
    assert response.status_code == 302 and reverse("accounts:login") in response.url

    intruder = User.objects.create_user(username="intruder", password="brake-fluid-2026")
    client.force_login(intruder)
    assert client.post(url, {"no_budget": "on"}).status_code == 404

    client.force_login(owner)
    assert client.get(url).status_code == 405

    vehicle.refresh_from_db()
    assert vehicle.budget == Decimal("1000.00")


def test_bar_fills_to_budget_then_overflows_in_red():
    summary = BudgetSummary(
        budget=Decimal("1000"),
        spent=Decimal("700"),
        committed=Decimal("400"),
        planned=Decimal("100"),
    )

    assert summary.bar_segments == [
        ("Spent", Decimal("700"), Decimal("58.33"), "bg-success"),
        ("Committed", Decimal("300"), Decimal("25.00"), "bg-warning"),
        ("Over budget by", Decimal("200"), Decimal("16.67"), "bg-error"),
    ]


def test_bar_within_budget_has_no_overflow_and_no_budget_has_no_bar():
    within = BudgetSummary(
        budget=Decimal("1000"), spent=Decimal("250"), committed=Decimal("0"), planned=Decimal("250")
    )
    assert [label for label, *_ in within.bar_segments] == ["Spent", "Planned"]
    assert sum(width for _, _, width, _ in within.bar_segments) == Decimal("50.00")

    no_budget = BudgetSummary(
        budget=None, spent=Decimal("250"), committed=Decimal("0"), planned=Decimal("0")
    )
    assert no_budget.bar_segments == []


def test_no_budget_status_buttons_never_ask(db, owner, vehicle):
    vehicle.budget = None
    vehicle.save()
    part = Part.objects.create(vehicle=vehicle, name="Turbo", price=Decimal("99999.00"))

    assert budget_for(vehicle).over_budget_after(part, S.ORDERED) is None
