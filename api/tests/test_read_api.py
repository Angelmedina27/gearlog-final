from datetime import date
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from garage.models import MaintenanceLog, Part, Tag, Vehicle

User = get_user_model()
# In the order make_garage() returns its records.
ENDPOINTS = ("vehicles", "parts", "maintenance-logs")


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def owner(db):
    return User.objects.create_user(username="wrxowner", password="brake-fluid-2026")


def make_garage(user, vin):
    """One vehicle with one part and one maintenance log, all owned by `user`."""
    vehicle = Vehicle.objects.create(owner=user, vin=vin, year=2003, make="HONDA", model="Accord")
    part = Part.objects.create(vehicle=vehicle, name="Intake", price=Decimal("250.00"))
    log = MaintenanceLog.objects.create(
        vehicle=vehicle,
        service="Oil change",
        date=date(2026, 11, 2),
        mileage=84210,
        cost=Decimal("59.99"),
    )
    return vehicle, part, log


def as_user(client, user):
    token, _ = Token.objects.get_or_create(user=user)
    client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
    return client


def test_token_from_credentials_opens_the_api_and_missing_or_bad_tokens_get_401(api_client, owner):
    response = api_client.post(
        "/api/token/", {"username": "wrxowner", "password": "brake-fluid-2026"}
    )
    assert response.status_code == 200
    token = response.json()["token"]

    assert (
        api_client.post("/api/token/", {"username": "wrxowner", "password": "nope"}).status_code
        == 400
    )

    assert api_client.get("/api/vehicles/").status_code == 401, "no token"

    api_client.credentials(HTTP_AUTHORIZATION="Token not-a-real-token")
    assert api_client.get("/api/vehicles/").status_code == 401, "bad token"

    api_client.credentials(HTTP_AUTHORIZATION=f"Token {token}")
    assert api_client.get("/api/vehicles/").status_code == 200, "valid token"


@pytest.mark.parametrize("endpoint", ENDPOINTS)
def test_lists_show_only_the_callers_records_and_other_users_ids_are_404(
    api_client, owner, endpoint
):
    other = User.objects.create_user(username="someoneelse", password="brake-fluid-2026")
    mine = dict(zip(ENDPOINTS, make_garage(owner, "1HGCM82693A004176"), strict=True))
    theirs = dict(zip(ENDPOINTS, make_garage(other, "1HGCM82693A004176"), strict=True))
    as_user(api_client, owner)

    response = api_client.get(f"/api/{endpoint}/")
    assert response.status_code == 200
    assert [row["id"] for row in response.json()] == [mine[endpoint].pk]

    assert api_client.get(f"/api/{endpoint}/{mine[endpoint].pk}/").status_code == 200
    assert api_client.get(f"/api/{endpoint}/{theirs[endpoint].pk}/").status_code == 404


def test_tags_list_the_global_set_and_parts_and_logs_show_tag_ids(api_client, owner):
    _, part, log = make_garage(owner, "1HGCM82693A004176")
    engine, brakes = Tag.objects.get(name="Engine"), Tag.objects.get(name="Brakes")
    part.tags.set([engine, brakes])
    log.tags.set([brakes])
    as_user(api_client, owner)

    response = api_client.get("/api/tags/")
    assert response.status_code == 200
    assert response.json() == [{"id": t.pk, "name": t.name} for t in Tag.objects.order_by("name")]
    assert {"Engine", "Drivetrain", "Suspension", "Electrical"} <= {
        t["name"] for t in response.json()
    }

    assert sorted(api_client.get(f"/api/parts/{part.pk}/").json()["tags"]) == sorted(
        [engine.pk, brakes.pk]
    )
    assert api_client.get(f"/api/maintenance-logs/{log.pk}/").json()["tags"] == [brakes.pk]


@pytest.mark.parametrize("endpoint", [*ENDPOINTS, "tags"])
def test_every_endpoint_needs_a_token(api_client, db, endpoint):
    assert api_client.get(f"/api/{endpoint}/").status_code == 401


@pytest.mark.parametrize("endpoint", ENDPOINTS)
def test_endpoints_are_read_only_in_this_phase(api_client, owner, endpoint):
    records = dict(zip(ENDPOINTS, make_garage(owner, "1HGCM82693A004176"), strict=True))
    as_user(api_client, owner)

    assert api_client.post(f"/api/{endpoint}/", {}).status_code == 405
    assert api_client.delete(f"/api/{endpoint}/{records[endpoint].pk}/").status_code == 405


def test_records_never_expose_the_owner_or_a_direct_receipt_file(api_client, owner):
    make_garage(owner, "1HGCM82693A004176")
    as_user(api_client, owner)

    vehicle = api_client.get("/api/vehicles/").json()[0]
    assert "owner" not in vehicle
    assert vehicle["vin"] == "1HGCM82693A004176"
    assert "receipt" not in api_client.get("/api/parts/").json()[0]
    assert "receipt" not in api_client.get("/api/maintenance-logs/").json()[0]
