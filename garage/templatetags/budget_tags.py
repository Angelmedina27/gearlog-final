from django import template

from garage.budget import money

register = template.Library()


@register.simple_tag
def status_actions(part, budget):
    """The part's allowed status buttons, each flagged when it would push Available now below 0.

    Returns [{"target", "label", "over_to"}], where over_to is the new (negative) Available now
    for an over-budget move, else None.
    """
    return [
        {"target": target, "label": label, "over_to": budget.over_budget_after(part, target)}
        for target, label in part.allowed_transitions
    ]


@register.filter
def dollars(amount):
    return "" if amount is None else money(amount)
