"""The /history/ query: every part or service record across one user's garage.

All state comes from GET parameters, so the same URL always reproduces the same view.
Parameters: kind (parts|service), q, vehicle (id), status (parts only), tag (id, repeatable,
match any), sort, page.
"""

from dataclasses import dataclass, field, replace
from decimal import Decimal

from django.core.paginator import Page, Paginator
from django.db.models import CharField, Q, Sum, Value
from django.db.models.functions import Cast, Concat, Lower
from django.http import QueryDict

from .models import MaintenanceLog, Part, Tag, Vehicle

PER_PAGE = 10
DEFAULT_KIND = "parts"
DEFAULT_SORT = "newest"


@dataclass(frozen=True)
class Kind:
    model: type
    name_field: str
    money_field: str
    noun: str  # plural, for the summary line


KINDS = {
    "parts": Kind(Part, "name", "price", "parts"),
    "service": Kind(MaintenanceLog, "service", "cost", "service logs"),
}

SORTS = {
    "newest": "Newest first",
    "oldest": "Oldest first",
    "cost_desc": "Cost: high → low",
    "cost_asc": "Cost: low → high",
    "name": "Name A → Z",
}


def _order_by(sort, kind):
    money, name = kind.money_field, kind.name_field
    return {
        "newest": ["-date", "-created_at", "-pk"],
        "oldest": ["date", "created_at", "pk"],
        "cost_desc": [f"-{money}", "-date", "-pk"],
        "cost_asc": [money, "-date", "-pk"],
        "name": [Lower(name), name, "-date", "-pk"],
    }[sort]


@dataclass(frozen=True)
class HistoryFilters:
    """The page's state, parsed (and cleaned) from GET parameters."""

    kind: str = DEFAULT_KIND
    q: str = ""
    vehicle: Vehicle | None = None
    status: str = ""
    tags: tuple = ()  # selected Tag objects
    sort: str = DEFAULT_SORT
    vehicles: tuple = field(default=(), compare=False)  # the user's vehicles, for the select

    @classmethod
    def from_params(cls, user, params):
        vehicles = tuple(Vehicle.objects.filter(owner=user).order_by("year", "make", "model"))
        vehicle_id = params.get("vehicle", "")
        # Someone else's (or a made-up) vehicle id is simply ignored.
        vehicle = next((v for v in vehicles if str(v.pk) == vehicle_id), None)
        tag_ids = [int(t) for t in params.getlist("tag") if t.isdigit()]
        return cls(
            kind=params.get("kind") if params.get("kind") in KINDS else DEFAULT_KIND,
            q=params.get("q", "").strip(),
            vehicle=vehicle,
            status=params.get("status") if params.get("status") in Part.Status.values else "",
            tags=tuple(Tag.objects.filter(pk__in=tag_ids)) if tag_ids else (),
            sort=params.get("sort") if params.get("sort") in SORTS else DEFAULT_SORT,
            vehicles=vehicles,
        )

    @property
    def tag_ids(self):
        return [tag.pk for tag in self.tags]

    @property
    def status_applies(self):
        return self.kind == "parts"

    @property
    def status_label(self):
        return Part.Status(self.status).label if self.status else ""

    def url(self, page=None, **changes):
        """A query string for this state with `changes` applied. Leaving out `page` means
        page 1, so every filter, sort or toggle change starts again from the first page."""
        state = replace(self, **changes)
        params = QueryDict(mutable=True)
        if state.kind != DEFAULT_KIND:
            params["kind"] = state.kind
        if state.q:
            params["q"] = state.q
        if state.vehicle:
            params["vehicle"] = state.vehicle.pk
        if state.status:
            params["status"] = state.status
        if state.tags:
            params.setlist("tag", [str(tag.pk) for tag in state.tags])
        if state.sort != DEFAULT_SORT:
            params["sort"] = state.sort
        if page and page > 1:
            params["page"] = page
        return f"?{params.urlencode()}" if params else "?"

    def chips(self):
        """[(label, url that removes just that filter)] for the active filters."""
        chips = []
        if self.q:
            chips.append((f"“{self.q}”", self.url(q="")))
        if self.vehicle:
            chips.append((self.vehicle.display_name, self.url(vehicle=None)))
        if self.status and self.status_applies:
            chips.append((self.status_label, self.url(status="")))
        for tag in self.tags:
            chips.append((tag.name, self.url(tags=tuple(t for t in self.tags if t != tag))))
        return chips

    def clear_url(self):
        """Clear every filter and the sort, staying on the current Parts/Service side."""
        return HistoryFilters(kind=self.kind).url()


def _vehicle_label():
    """The vehicle's year, make, model and nickname as one searchable string."""
    return Concat(
        Cast("vehicle__year", CharField()),
        Value(" "),
        "vehicle__make",
        Value(" "),
        "vehicle__model",
        Value(" "),
        "vehicle__nickname",
        output_field=CharField(),
    )


def _keyword_filter(model, name_field, q):
    """Case-insensitive match on name, notes, vehicle and tag names."""
    tagged = model.objects.filter(tags__name__icontains=q).values("pk")
    return (
        Q(**{f"{name_field}__icontains": q})
        | Q(notes__icontains=q)
        | Q(vehicle_label__icontains=q)
        | Q(pk__in=tagged)
    )


def _filtered(user, filters, kind_key):
    kind = KINDS[kind_key]
    records = kind.model.objects.filter(vehicle__owner=user)
    if filters.q:
        records = records.annotate(vehicle_label=_vehicle_label()).filter(
            _keyword_filter(kind.model, kind.name_field, filters.q)
        )
    if filters.vehicle:
        records = records.filter(vehicle=filters.vehicle)
    # Status only means something for parts; on Service it is ignored.
    if kind_key == "parts" and filters.status:
        records = records.filter(status=filters.status)
    if filters.tags:
        # Match any selected tag; a subquery keeps a record with several of them to one row.
        with_tags = kind.model.objects.filter(tags__in=filters.tag_ids).values("pk")
        records = records.filter(pk__in=with_tags)
    return records


@dataclass(frozen=True)
class HistoryResult:
    filters: HistoryFilters
    page: Page  # this page's records
    count: int  # every record matching the filters, across all pages
    total: Decimal  # their summed cost
    parts_count: int  # matches on each side of the Parts / Service toggle
    service_count: int

    @property
    def noun(self):
        return KINDS[self.filters.kind].noun


def build_history(user, params):
    filters = HistoryFilters.from_params(user, params)
    kind = KINDS[filters.kind]
    records = _filtered(user, filters, filters.kind)
    other_kind = "service" if filters.kind == "parts" else "parts"
    other_count = _filtered(user, filters, other_kind).count()

    total = records.aggregate(total=Sum(kind.money_field))["total"] or Decimal("0.00")
    records = (
        records.select_related("vehicle")
        .prefetch_related("tags")
        .order_by(*_order_by(filters.sort, kind))
    )
    # get_page() turns a junk page into 1 and an out-of-range one into the last page.
    page = Paginator(records, PER_PAGE).get_page(params.get("page"))
    counts = {filters.kind: page.paginator.count, other_kind: other_count}
    return HistoryResult(
        filters=filters,
        page=page,
        count=page.paginator.count,
        total=total,
        parts_count=counts["parts"],
        service_count=counts["service"],
    )
