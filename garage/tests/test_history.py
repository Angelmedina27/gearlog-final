from datetime import date
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from garage.models import MaintenanceLog, Part, Tag, Vehicle

User = get_user_model()
S = Part.Status


@pytest.fixture
def owner(db):
    return User.objects.create_user(username="wrxowner", password="brake-fluid-2026")


@pytest.fixture
def stranger(db):
    return User.objects.create_user(username="stranger", password="not-your-garage-2026")


def make_vehicle(owner, vin="1HGCM82693A004176", **kwargs):
    fields = {"year": 2015, "make": "Subaru", "model": "WRX", **kwargs}
    return Vehicle.objects.create(owner=owner, vin=vin, **fields)


def make_part(vehicle, name, price="100.00", tags=(), **kwargs):
    part = Part.objects.create(vehicle=vehicle, name=name, price=Decimal(price), **kwargs)
    part.tags.set(Tag.objects.filter(name__in=tags))
    return part


def make_log(vehicle, service, cost="50.00", tags=(), **kwargs):
    kwargs.setdefault("mileage", 84000)
    log = MaintenanceLog.objects.create(
        vehicle=vehicle, service=service, cost=Decimal(cost), **kwargs
    )
    log.tags.set(Tag.objects.filter(name__in=tags))
    return log


def history(client, **params):
    return client.get(reverse("garage:history"), params)


def names(response):
    return {str(getattr(r, "name", None) or r.service) for r in response.context["records"]}


def test_keyword_search_matches_name_notes_vehicle_and_tags_of_own_records_only(
    client, owner, stranger
):
    wrx = make_vehicle(owner, nickname="Blue Bomber")
    tacoma = make_vehicle(owner, vin="5TEWN72N0XZ123456", year=1999, make="Toyota", model="Tacoma")
    make_part(wrx, "Turbo inlet pipe")  # matches by name
    make_part(tacoma, "Shift knob", notes="Bought from TURBOSMART")  # matches by notes
    make_part(tacoma, "Downpipe", tags=["Engine"])  # no match
    make_part(tacoma, "Coilovers", tags=["Suspension"])  # no match
    # Someone else's matching part must never show up.
    theirs = make_vehicle(stranger)
    make_part(theirs, "Turbo kit")

    client.force_login(owner)

    assert names(history(client, q="turbo")) == {"Turbo inlet pipe", "Shift knob"}
    assert names(history(client, q="bomber")) == {"Turbo inlet pipe"}  # vehicle nickname
    assert names(history(client, q="tacoma")) == {"Shift knob", "Downpipe", "Coilovers"}
    assert names(history(client, q="SUSPENSION")) == {"Coilovers"}  # tag name
    assert names(history(client)) == {"Turbo inlet pipe", "Shift knob", "Downpipe", "Coilovers"}


def test_pagination_shows_ten_rows_clamps_out_of_range_pages_and_totals_cover_every_page(
    client, owner
):
    wrx = make_vehicle(owner)
    # Twelve parts, prices $10..$120, dated Dec 1..12 so "newest first" is predictable.
    for i in range(1, 13):
        make_part(wrx, f"Part {i:02}", price=f"{i * 10}.00", date=date(2026, 12, i))
    client.force_login(owner)

    first = history(client)
    assert len(first.context["records"]) == 10
    assert first.context["page_obj"].number == 1
    assert first.context["result_count"] == 12
    assert first.context["result_total"] == Decimal("780.00")  # all 12, not just this page

    second = history(client, page=2)
    assert names(second) == {"Part 02", "Part 01"}  # the two oldest
    assert second.context["result_total"] == Decimal("780.00")

    for bad_page in ("99", "0", "abc"):
        response = history(client, page=bad_page)
        assert response.status_code == 200
    assert history(client, page=99).context["page_obj"].number == 2  # clamps to the last page
    assert history(client, page="abc").context["page_obj"].number == 1

    # Totals follow the filter, across every page of it.
    filtered = history(client, q="Part 1")  # Part 10, 11, 12
    assert filtered.context["result_count"] == 3
    assert filtered.context["result_total"] == Decimal("330.00")


def test_service_view_ignores_status_filter_and_tag_pills_match_any_selected_tag(client, owner):
    wrx = make_vehicle(owner)
    make_part(wrx, "Downpipe", tags=["Engine"], status=S.INSTALLED)
    make_part(wrx, "Big brake kit", tags=["Brakes", "Engine"], status=S.ORDERED)  # both tags
    make_part(wrx, "Coilovers", tags=["Suspension"], status=S.INSTALLED)
    make_log(wrx, "Oil change", tags=["Engine"])
    make_log(wrx, "Brake fluid flush", tags=["Brakes"])
    make_log(wrx, "Alignment", tags=["Suspension"])
    engine, brakes = (Tag.objects.get(name=n).pk for n in ("Engine", "Brakes"))
    client.force_login(owner)

    # Tag pills match ANY selected tag, and a part with both tags is listed once.
    parts = history(client, tag=[engine, brakes])
    assert [r.name for r in parts.context["records"]].count("Big brake kit") == 1
    assert names(parts) == {"Downpipe", "Big brake kit"}
    assert parts.context["result_count"] == 2

    # On Parts the status filter applies...
    assert names(history(client, status=S.INSTALLED)) == {"Downpipe", "Coilovers"}

    # ...on Service it is ignored instead of hiding every log.
    service = history(client, kind="service", status=S.INSTALLED)
    assert names(service) == {"Oil change", "Brake fluid flush", "Alignment"}
    assert names(history(client, kind="service", tag=[engine, brakes])) == {
        "Oil change",
        "Brake fluid flush",
    }


def test_vehicle_filter_limits_to_one_car_and_ignores_someone_elses_vehicle(
    client, owner, stranger
):
    wrx = make_vehicle(owner)
    tacoma = make_vehicle(owner, vin="5TEWN72N0XZ123456", year=1999, make="Toyota", model="Tacoma")
    make_part(wrx, "Downpipe")
    make_part(tacoma, "Lift kit")
    make_log(tacoma, "Oil change")
    theirs = make_vehicle(stranger)
    make_part(theirs, "Their part")
    client.force_login(owner)

    assert names(history(client, vehicle=tacoma.pk)) == {"Lift kit"}
    assert names(history(client, kind="service", vehicle=wrx.pk)) == set()
    # Another user's vehicle id reveals nothing: the filter is dropped, not applied.
    response = history(client, vehicle=theirs.pk)
    assert names(response) == {"Downpipe", "Lift kit"}
    assert response.context["filters"].vehicle is None


@pytest.mark.parametrize(
    ("sort", "expected"),
    [
        ("newest", ["Clutch", "brake lines", "Axle"]),
        ("oldest", ["Axle", "brake lines", "Clutch"]),
        ("cost_desc", ["Axle", "Clutch", "brake lines"]),
        ("cost_asc", ["brake lines", "Clutch", "Axle"]),
        ("name", ["Axle", "brake lines", "Clutch"]),  # A to Z, ignoring case
        ("bogus", ["Clutch", "brake lines", "Axle"]),  # unknown sort falls back to newest
    ],
)
def test_each_sort_option_orders_the_results(client, owner, sort, expected):
    wrx = make_vehicle(owner)
    make_part(wrx, "Axle", price="900.00", date=date(2026, 1, 1))
    make_part(wrx, "brake lines", price="80.00", date=date(2026, 2, 1))
    make_part(wrx, "Clutch", price="450.00", date=date(2026, 3, 1))
    client.force_login(owner)

    response = history(client, sort=sort)

    assert [r.name for r in response.context["records"]] == expected


def test_service_sorts_by_cost_and_name(client, owner):
    wrx = make_vehicle(owner)
    make_log(wrx, "oil change", cost="60.00")
    make_log(wrx, "Alignment", cost="120.00")
    client.force_login(owner)

    by_cost = history(client, kind="service", sort="cost_desc").context["records"]
    by_name = history(client, kind="service", sort="name").context["records"]
    assert [r.service for r in by_cost] == ["Alignment", "oil change"]
    assert [r.service for r in by_name] == ["Alignment", "oil change"]


def test_toggle_counts_follow_the_shared_filters(client, owner):
    wrx = make_vehicle(owner)
    make_part(wrx, "Downpipe", tags=["Engine"], status=S.INSTALLED)
    make_part(wrx, "Coilovers", tags=["Suspension"])
    make_log(wrx, "Oil change", tags=["Engine"])
    make_log(wrx, "Alignment", tags=["Suspension"])
    make_log(wrx, "Spark plugs", tags=["Engine"])
    engine = Tag.objects.get(name="Engine").pk
    client.force_login(owner)

    result = history(client, tag=engine).context["result"]
    assert (result.parts_count, result.service_count) == (1, 2)
    # Status narrows the Parts count only.
    result = history(client, kind="service", status=S.PLANNED).context["result"]
    assert (result.parts_count, result.service_count) == (1, 3)


def test_service_view_shows_service_columns_and_disables_the_status_filter(client, owner):
    wrx = make_vehicle(owner)
    make_log(wrx, "Brake fluid flush", cost="89.99", mileage=84210, notes="Midtown Auto")
    client.force_login(owner)

    html = history(client, kind="service").content.decode()

    assert "Mileage" in html
    assert "84,210 mi" in html
    assert "$89.99" in html
    assert "Midtown Auto" in html
    assert "Part status (n/a for service)" in html
    assert '<select name="status" class="select select-sm" disabled>' in html


def test_summary_and_empty_state(client, owner):
    wrx = make_vehicle(owner)
    make_part(wrx, "Downpipe", price="1234.50")
    client.force_login(owner)

    assert "1 part" in history(client).content.decode()
    assert "$1,234.50 total" in history(client).content.decode()
    empty = history(client, q="nothing like this").content.decode()
    assert "No parts match these filters." in empty
    assert "Clear all filters" in empty


def test_keyword_matches_are_highlighted_and_escaped(client, owner):
    wrx = make_vehicle(owner)
    make_part(wrx, "Turbo <b>inlet</b>", notes="big turbo")
    client.force_login(owner)

    html = history(client, q="TURBO").content.decode()

    assert '<mark class="bg-warning/50 rounded-sm">Turbo</mark> &lt;b&gt;inlet&lt;/b&gt;' in html
    assert 'big <mark class="bg-warning/50 rounded-sm">turbo</mark>' in html


def test_active_filters_become_chips_that_remove_just_that_filter(client, owner):
    wrx = make_vehicle(owner)
    make_part(wrx, "Downpipe", tags=["Engine"])
    engine = Tag.objects.get(name="Engine")
    client.force_login(owner)

    response = history(client, q="pipe", tag=engine.pk, sort="oldest", page=1)
    chips = dict(response.context["filters"].chips())

    assert chips == {
        "“pipe”": f"?tag={engine.pk}&sort=oldest",
        "Engine": "?q=pipe&sort=oldest",
    }
    assert response.context["filters"].clear_url() == "?"
    assert history(client, kind="service", q="x").context["filters"].clear_url() == "?kind=service"


def test_pager_links_keep_the_filters_and_receipt_links_use_the_protected_view(
    client, owner, settings, tmp_path
):
    settings.MEDIA_ROOT = tmp_path / "media"
    wrx = make_vehicle(owner)
    for i in range(11):
        make_part(wrx, f"Bolt {i}", tags=["Engine"])
    with_receipt = make_part(wrx, "Header", tags=["Engine"], date=date(2030, 1, 1))
    with_receipt.receipt = SimpleUploadedFile("r.pdf", b"%PDF-1.7\n", "application/pdf")
    with_receipt.save()
    engine = Tag.objects.get(name="Engine").pk
    client.force_login(owner)

    html = history(client, tag=engine).content.decode()

    assert f'href="/history/?tag={engine}&amp;page=2"' in html
    assert f'href="/parts/{with_receipt.pk}/receipt/"' in html
    assert "/media/" not in html


def test_htmx_request_gets_only_the_results_region_and_a_direct_load_gets_the_full_page(
    client, owner
):
    make_part(make_vehicle(owner), "Downpipe")
    client.force_login(owner)
    url = reverse("garage:history") + "?q=down"

    full = client.get(url)
    fragment = client.get(url, headers={"HX-Request": "true"})
    restore = client.get(url, headers={"HX-Request": "true", "HX-History-Restore-Request": "true"})

    assert b"<html" in full.content and b"</mark>pipe" in full.content
    assert b"<html" not in fragment.content
    assert fragment.content.decode().lstrip().startswith('<div id="history"')
    assert b"</mark>pipe" in fragment.content
    assert b"<html" in restore.content  # back-button restores need the whole page
    assert "HX-Request" in full["Vary"]


def test_history_requires_login(client):
    response = client.get(reverse("garage:history"))

    assert response.status_code == 302
    assert response.url.startswith(reverse("accounts:login"))
