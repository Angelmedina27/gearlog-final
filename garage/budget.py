"""The one build-budget calculation, shared by the vehicle page, HTMX fragments and the API.

Everything is computed live from the vehicle's parts; nothing is stored.
"""

from dataclasses import dataclass
from decimal import Decimal

from django.db.models import Sum

from .models import Part

ZERO = Decimal("0.00")
# Statuses whose price counts against Available now (Spent + Committed).
USES_MONEY = {Part.Status.ORDERED, Part.Status.INSTALLED, Part.Status.NEEDS_REPLACEMENT}


def money(amount):
    """Format a Decimal as dollars: $1,234.50, or −$100.00 for negatives."""
    sign = "−" if amount < 0 else ""
    return f"{sign}${abs(amount):,.2f}"


@dataclass(frozen=True)
class BudgetAlert:
    level: str  # "error", "warning" or "info"
    message: str

    @property
    def css_class(self):
        # Written out in full so Tailwind's source scan keeps these classes in the build.
        return {"error": "alert-error", "warning": "alert-warning", "info": "alert-info"}[
            self.level
        ]


@dataclass(frozen=True)
class BudgetSummary:
    budget: Decimal | None
    spent: Decimal
    committed: Decimal
    planned: Decimal

    @property
    def available_now(self):
        """Budget − Spent − Committed, or None when the vehicle has no budget."""
        if self.budget is None:
            return None
        return self.budget - self.spent - self.committed

    @property
    def after_plans(self):
        """Available now − Planned, or None when the vehicle has no budget."""
        if self.budget is None:
            return None
        return self.available_now - self.planned

    def over_budget_after(self, part, target):
        """If moving `part` to `target` would push Available now below 0, the new Available now.

        Returns None when the move is within budget, frees money, or there is no budget.
        Only a move that newly uses money (Planned → Ordered or Installed) can go over:
        Ordered → Installed just moves money from Committed to Spent.
        """
        if self.budget is None:
            return None
        delta = (part.price if target in USES_MONEY else ZERO) - (
            part.price if part.status in USES_MONEY else ZERO
        )
        new_available = self.available_now - delta
        return new_available if delta > 0 and new_available < 0 else None

    @property
    def bar_segments(self):
        """Stacked-bar pieces against the budget: [(label, amount, width %, color class)].

        Spent, Committed and Planned fill the bar up to the budget in that order; anything
        beyond the budget is one red overflow piece. Empty without a budget (no bar is shown).
        """
        if self.budget is None:
            return []
        total = self.spent + self.committed + self.planned
        scale = max(self.budget, total)
        if scale <= 0:
            return []
        segments = []
        room = self.budget
        for label, amount, color in (
            ("Spent", self.spent, "bg-success"),
            ("Committed", self.committed, "bg-warning"),
            ("Planned", self.planned, "bg-info"),
        ):
            inside = max(ZERO, min(amount, room))
            room -= inside
            segments.append((label, inside, color))
        segments.append(("Over budget by", max(ZERO, total - self.budget), "bg-error"))
        return [
            (label, amount, (amount * 100 / scale).quantize(Decimal("0.01")), color)
            for label, amount, color in segments
            if amount > 0
        ]

    @property
    def formula(self):
        """The plain-language formula line, with the current numbers filled in."""
        if self.budget is None:
            return "No budget set: GearLog only reports totals, never warns."
        return (
            f"Available now = Budget {money(self.budget)} − Spent {money(self.spent)} "
            f"− Committed {money(self.committed)} = {money(self.available_now)}. "
            f"After plans = Available now {money(self.available_now)} "
            f"− Planned {money(self.planned)} = {money(self.after_plans)}."
        )

    @property
    def alert(self):
        """The single most important budget alert, or None (never any without a budget).

        Priority: over budget, then planned parts would go over, then less than 10% left.
        """
        if self.budget is None:
            return None
        if self.available_now < 0:
            return BudgetAlert("error", f"Over budget by {money(-self.available_now)}.")
        if self.after_plans < 0:
            return BudgetAlert(
                "warning",
                f"Your planned parts would put you {money(-self.after_plans)} over "
                "budget if you buy them all.",
            )
        if self.available_now < self.budget * Decimal("0.10"):
            return BudgetAlert("info", "Heads up: less than 10% left of this build budget.")
        return None


def budget_for(vehicle):
    """Return the vehicle's live budget figures."""
    S = Part.Status
    totals = dict(
        vehicle.parts.values("status").annotate(total=Sum("price")).values_list("status", "total")
    )

    def total(*statuses):
        return sum((totals.get(s) or ZERO for s in statuses), ZERO)

    return BudgetSummary(
        budget=vehicle.budget,
        spent=total(S.INSTALLED, S.NEEDS_REPLACEMENT),
        committed=total(S.ORDERED),
        planned=total(S.PLANNED),
    )


def maintenance_total(vehicle):
    """Sum of the vehicle's maintenance costs. Informational only: never part of the budget."""
    return vehicle.maintenance_logs.aggregate(total=Sum("cost"))["total"] or ZERO
