import html
import re
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

from garage.budget import BudgetSummary, budget_for
from garage.models import Part, Vehicle

User = get_user_model()
S = Part.Status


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


def figures(vehicle):
    b = budget_for(vehicle)
    return {
        "spent": b.spent,
        "committed": b.committed,
        "planned": b.planned,
        "available_now": b.available_now,
        "after_plans": b.after_plans,
    }


def test_budget_scenario_1000_budget_700_installed_400_part(vehicle):
    Part.objects.create(
        vehicle=vehicle, name="Exhaust", price=Decimal("700.00"), status=S.INSTALLED
    )

    # Planned: wishlist only.
    intake = Part.objects.create(vehicle=vehicle, name="Intake", price=Decimal("400.00"))
    assert figures(vehicle) == {
        "spent": Decimal("700.00"),
        "committed": Decimal("0.00"),
        "planned": Decimal("400.00"),
        "available_now": Decimal("300.00"),
        "after_plans": Decimal("-100.00"),
    }

    # Ordered: the money is committed.
    intake.change_status(S.ORDERED)
    assert figures(vehicle) == {
        "spent": Decimal("700.00"),
        "committed": Decimal("400.00"),
        "planned": Decimal("0.00"),
        "available_now": Decimal("-100.00"),
        "after_plans": Decimal("-100.00"),
    }

    # Installed: moves from Committed to Spent without double-counting.
    intake.change_status(S.INSTALLED)
    assert figures(vehicle) == {
        "spent": Decimal("1100.00"),
        "committed": Decimal("0.00"),
        "planned": Decimal("0.00"),
        "available_now": Decimal("-100.00"),
        "after_plans": Decimal("-100.00"),
    }

    # A later price edit on an Installed part changes Spent and Available now right away.
    intake.price = Decimal("350.00")
    intake.save()
    assert figures(vehicle) == {
        "spent": Decimal("1050.00"),
        "committed": Decimal("0.00"),
        "planned": Decimal("0.00"),
        "available_now": Decimal("-50.00"),
        "after_plans": Decimal("-50.00"),
    }

    # Needs Replacement keeps counting as Spent.
    intake.change_status(S.NEEDS_REPLACEMENT)
    assert figures(vehicle)["spent"] == Decimal("1050.00")


def summary(budget, spent="0", committed="0", planned="0"):
    return BudgetSummary(
        budget=None if budget is None else Decimal(budget),
        spent=Decimal(spent),
        committed=Decimal(committed),
        planned=Decimal(planned),
    )


@pytest.mark.parametrize(
    ("figures_", "level", "text"),
    [
        # Available now < 0 wins over everything, even when plans also overflow.
        (
            summary("1000", spent="700", committed="400", planned="400"),
            "error",
            "Over budget by $100.00",
        ),
        # Otherwise After plans < 0 warns, even when less than 10% is also left.
        (
            summary("1000", spent="950", planned="100"),
            "warning",
            "planned parts would put you $50.00 over",
        ),
        (
            summary("1000", spent="700", planned="400"),
            "warning",
            "planned parts would put you $100.00 over",
        ),
        # Otherwise less than 10% of the budget available is an info notice.
        (summary("1000", spent="950"), "info", "less than 10% left"),
        # Exactly 10% left, or plenty left: no alert.
        (summary("1000", spent="900"), None, None),
        (summary("1000", spent="300", committed="200", planned="100"), None, None),
    ],
)
def test_alert_priority(figures_, level, text):
    alert = figures_.alert
    if level is None:
        assert alert is None
    else:
        assert alert is not None
        assert alert.level == level
        assert text in alert.message


def test_no_budget_shows_totals_but_no_available_figures_or_alert():
    figures_ = summary(None, spent="5000", committed="2000", planned="9000")

    assert (figures_.spent, figures_.committed, figures_.planned) == (
        Decimal("5000"),
        Decimal("2000"),
        Decimal("9000"),
    )
    assert figures_.available_now is None
    assert figures_.after_plans is None
    assert figures_.alert is None


ROW_RE = re.compile(r'<tr id="part-(\d+)">(.*?)</tr>', re.DOTALL)
BUTTON_RE = re.compile(r'<button[^>]*\bname="status"[^>]*>.*?</button>', re.DOTALL)


def status_buttons(page, part):
    """{target status: whether that button asks "This goes over budget ... Continue anyway?"}"""
    rows = dict(ROW_RE.findall(page))
    buttons = {}
    for button in BUTTON_RE.findall(rows[str(part.pk)]):
        target = re.search(r'\bvalue="([^"]+)"', button).group(1)
        confirm = re.search(r'\bhx-confirm="([^"]*)"', button)
        text = html.unescape(confirm.group(1)) if confirm else ""
        buttons[target] = "This goes over budget" in text and "Continue anyway" in text
    return buttons


def test_over_budget_order_or_install_asks_to_continue_but_is_never_blocked(client, owner, vehicle):
    # $1,000 budget: $700 installed + $100 ordered leaves Available now at $200.
    exhaust = Part.objects.create(
        vehicle=vehicle, name="Exhaust", price=Decimal("700.00"), status=S.INSTALLED
    )
    gauge = Part.objects.create(
        vehicle=vehicle, name="Boost gauge", price=Decimal("100.00"), status=S.ORDERED
    )
    intake = Part.objects.create(vehicle=vehicle, name="Intake", price=Decimal("400.00"))
    oil_cap = Part.objects.create(vehicle=vehicle, name="Oil cap", price=Decimal("50.00"))
    client.force_login(owner)

    page = client.get(reverse("garage:vehicle_detail", args=[vehicle.pk])).content.decode()

    # Ordering or installing the $400 intake would leave Available now at −$200: confirm.
    assert status_buttons(page, intake) == {S.ORDERED: True, S.INSTALLED: True}
    # The $50 oil cap fits; installing an already-ordered part or cancelling an order
    # spends nothing new; flagging an installed part never prompts either.
    assert status_buttons(page, oil_cap) == {S.ORDERED: False, S.INSTALLED: False}
    assert status_buttons(page, gauge) == {S.INSTALLED: False, S.PLANNED: False}
    assert status_buttons(page, exhaust) == {S.NEEDS_REPLACEMENT: False}

    # "Continue anyway": the over-budget order goes through; the server never blocks it.
    response = client.post(
        reverse("garage:part_status", args=[intake.pk]),
        {"status": S.ORDERED},
        headers={"HX-Request": "true"},
    )
    assert response.status_code == 200
    intake.refresh_from_db()
    assert intake.status == S.ORDERED
    assert budget_for(vehicle).available_now == Decimal("-200.00")
