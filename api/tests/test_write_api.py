from garage.models import MaintenanceLog, Part, Tag, Vehicle

from .helpers import as_user, make_garage

VIN = "1HGCM82693A004176"


def test_writes_only_reach_the_callers_own_vehicles_and_vins_are_unique_per_owner(
    api_client, owner, other_user
):
    mine, my_part, my_log = make_garage(owner, VIN)
    theirs, _, _ = make_garage(other_user, "JF1GD29662G512345")
    as_user(api_client, owner)

    # A part or log can't be created on, or moved to, another user's vehicle.
    part = {"vehicle": theirs.pk, "name": "Coilovers", "price": "900.00"}
    log = {
        "vehicle": theirs.pk,
        "service": "Brake fluid",
        "date": "2026-11-20",
        "mileage": 85000,
        "cost": "80.00",
    }
    assert api_client.post("/api/parts/", part).status_code == 400
    assert api_client.post("/api/maintenance-logs/", log).status_code == 400
    assert api_client.patch(f"/api/parts/{my_part.pk}/", {"vehicle": theirs.pk}).status_code == 400
    assert (
        api_client.patch(f"/api/maintenance-logs/{my_log.pk}/", {"vehicle": theirs.pk}).status_code
        == 400
    )
    assert not theirs.parts.exclude(name="Intake").exists()
    assert not theirs.maintenance_logs.exclude(service="Oil change").exists()

    # ...but works on their own vehicle.
    assert api_client.post("/api/parts/", {**part, "vehicle": mine.pk}).status_code == 201
    assert api_client.post("/api/maintenance-logs/", {**log, "vehicle": mine.pk}).status_code == 201
    assert Part.objects.filter(vehicle=mine, name="Coilovers").exists()
    assert MaintenanceLog.objects.filter(vehicle=mine, service="Brake fluid").exists()

    # A VIN already in the caller's garage is rejected (in any case);
    # one that only another user owns is not.
    vehicle = {"year": 2002, "make": "SUBARU", "model": "Impreza"}
    duplicate = api_client.post("/api/vehicles/", {**vehicle, "vin": VIN.lower()})
    assert duplicate.status_code == 400
    assert "vin" in duplicate.json()

    created = api_client.post("/api/vehicles/", {**vehicle, "vin": "jf1gd29662g512345"})
    assert created.status_code == 201
    assert created.json()["vin"] == "JF1GD29662G512345"
    assert Vehicle.objects.filter(owner=owner, vin="JF1GD29662G512345").exists()


def test_status_changes_only_through_the_status_action_which_enforces_the_transition_table(
    api_client, owner, other_user
):
    mine, part, _ = make_garage(owner, VIN)
    _, their_part, _ = make_garage(other_user, VIN)
    as_user(api_client, owner)

    # Sending status in a create or update is ignored: new parts are Planned, status stays put.
    created = api_client.post(
        "/api/parts/",
        {"vehicle": mine.pk, "name": "Turbo", "price": "1500.00", "status": "installed"},
    )
    assert created.status_code == 201
    assert created.json()["status"] == "planned"
    assert Part.objects.get(pk=created.json()["id"]).status == Part.Status.PLANNED

    updated = api_client.patch(f"/api/parts/{part.pk}/", {"status": "installed", "price": "275.00"})
    assert updated.status_code == 200
    part.refresh_from_db()
    assert (part.status, str(part.price)) == (Part.Status.PLANNED, "275.00")

    # The status action applies allowed transitions...
    url = f"/api/parts/{part.pk}/status/"
    response = api_client.post(url, {"status": "ordered"})
    assert response.status_code == 200
    assert response.json()["status"] == "ordered"
    assert api_client.post(url, {"status": "installed"}).json()["status"] == "installed"
    part.refresh_from_db()
    assert part.status == Part.Status.INSTALLED

    # ...and rejects disallowed or unknown ones with 400, leaving the part unchanged.
    for target in ("ordered", "planned", "scrapped", ""):
        rejected = api_client.post(url, {"status": target})
        assert rejected.status_code == 400, target
        assert "status" in rejected.json(), target
    part.refresh_from_db()
    assert part.status == Part.Status.INSTALLED

    # Another user's part is 404 and untouched.
    assert (
        api_client.post(f"/api/parts/{their_part.pk}/status/", {"status": "ordered"}).status_code
        == 404
    )
    their_part.refresh_from_db()
    assert their_part.status == Part.Status.PLANNED


def budget_figures(api_client, vehicle):
    response = api_client.get(f"/api/vehicles/{vehicle.pk}/budget/")
    assert response.status_code == 200
    return response.json()


def test_budget_endpoint_returns_the_shared_figures_for_the_1000_700_400_scenario(
    api_client, owner, other_user
):
    vehicle = Vehicle.objects.create(
        owner=owner, vin=VIN, year=2003, make="HONDA", model="Accord", budget="1000.00"
    )
    Part.objects.create(
        vehicle=vehicle, name="Exhaust", price="700.00", status=Part.Status.INSTALLED
    )
    as_user(api_client, owner)

    # Add a $400 Planned part.
    created = api_client.post(
        "/api/parts/", {"vehicle": vehicle.pk, "name": "Coilovers", "price": "400.00"}
    )
    status_url = f"/api/parts/{created.json()['id']}/status/"
    assert budget_figures(api_client, vehicle) == {
        "budget": "1000.00",
        "spent": "700.00",
        "committed": "0.00",
        "planned": "400.00",
        "available_now": "300.00",
        "after_plans": "-100.00",
    }

    # Order it: the money moves to Committed and Available now goes negative (warned, not blocked).
    assert api_client.post(status_url, {"status": "ordered"}).status_code == 200
    assert budget_figures(api_client, vehicle) == {
        "budget": "1000.00",
        "spent": "700.00",
        "committed": "400.00",
        "planned": "0.00",
        "available_now": "-100.00",
        "after_plans": "-100.00",
    }

    # Install it: Committed moves to Spent without double-counting.
    assert api_client.post(status_url, {"status": "installed"}).status_code == 200
    assert budget_figures(api_client, vehicle) == {
        "budget": "1000.00",
        "spent": "1100.00",
        "committed": "0.00",
        "planned": "0.00",
        "available_now": "-100.00",
        "after_plans": "-100.00",
    }

    # No budget: the totals are still there, the Available figures are null.
    assert api_client.patch(f"/api/vehicles/{vehicle.pk}/", {"budget": ""}).status_code == 200
    assert budget_figures(api_client, vehicle) == {
        "budget": None,
        "spent": "1100.00",
        "committed": "0.00",
        "planned": "0.00",
        "available_now": None,
        "after_plans": None,
    }

    # Another user's vehicle is 404.
    theirs, _, _ = make_garage(other_user, VIN)
    assert api_client.get(f"/api/vehicles/{theirs.pk}/budget/").status_code == 404


def test_money_cant_be_negative_and_bad_vins_are_rejected(api_client, owner):
    vehicle, part, log = make_garage(owner, VIN)
    as_user(api_client, owner)

    bad_part = api_client.post(
        "/api/parts/", {"vehicle": vehicle.pk, "name": "Refund?", "price": "-5.00"}
    )
    assert bad_part.status_code == 400
    assert "price" in bad_part.json()
    assert api_client.patch(f"/api/parts/{part.pk}/", {"price": "-1"}).status_code == 400
    bad_cost = api_client.patch(f"/api/maintenance-logs/{log.pk}/", {"cost": "-0.01"})
    assert bad_cost.status_code == 400
    assert "cost" in bad_cost.json()
    assert api_client.patch(f"/api/vehicles/{vehicle.pk}/", {"budget": "-10"}).status_code == 400

    for vin in ("1HGCM82693A00417", "1HGCM82693A0041760", "1HGCM82693A00417O"):
        response = api_client.post(
            "/api/vehicles/", {"vin": vin, "year": 2003, "make": "HONDA", "model": "Accord"}
        )
        assert response.status_code == 400, vin
        assert "vin" in response.json(), vin
    assert Vehicle.objects.filter(owner=owner).count() == 1


def test_update_and_delete_own_records_and_404_for_other_users(api_client, owner, other_user):
    vehicle, part, log = make_garage(owner, VIN)
    theirs = make_garage(other_user, "JF1GD29662G512345")
    as_user(api_client, owner)

    # Saving a vehicle with its own VIN is not a duplicate.
    response = api_client.patch(f"/api/vehicles/{vehicle.pk}/", {"vin": VIN, "nickname": "Daily"})
    assert response.status_code == 200
    assert response.json()["nickname"] == "Daily"

    # Other users' records can't be updated or deleted, and look like they don't exist.
    for endpoint, record in zip(("vehicles", "parts", "maintenance-logs"), theirs, strict=True):
        url = f"/api/{endpoint}/{record.pk}/"
        assert api_client.patch(url, {"notes": "mine now"}).status_code == 404
        assert api_client.delete(url).status_code == 404
        assert type(record).objects.filter(pk=record.pk).exists()

    assert api_client.delete(f"/api/parts/{part.pk}/").status_code == 204
    assert api_client.delete(f"/api/maintenance-logs/{log.pk}/").status_code == 204
    assert not Part.objects.filter(pk=part.pk).exists()
    assert not MaintenanceLog.objects.filter(pk=log.pk).exists()

    # Deleting a vehicle cascades to its parts and logs.
    _, part2, log2 = make_garage(owner, "1HGCM82693A004177")
    assert api_client.delete(f"/api/vehicles/{part2.vehicle_id}/").status_code == 204
    assert not Part.objects.filter(pk=part2.pk).exists()
    assert not MaintenanceLog.objects.filter(pk=log2.pk).exists()


def test_tags_are_assigned_by_id_and_replaces_is_read_only(api_client, owner, other_user):
    vehicle, part, _ = make_garage(owner, VIN)
    _, their_part, _ = make_garage(other_user, VIN)
    engine, brakes = Tag.objects.get(name="Engine"), Tag.objects.get(name="Brakes")
    as_user(api_client, owner)

    response = api_client.post(
        "/api/parts/",
        {
            "vehicle": vehicle.pk,
            "name": "Big brake kit",
            "price": "1200.00",
            "tags": [engine.pk, brakes.pk],
            "replaces": their_part.pk,
        },
    )
    assert response.status_code == 201
    created = Part.objects.get(pk=response.json()["id"])
    assert set(created.tags.all()) == {engine, brakes}
    assert created.replaces is None

    assert (
        api_client.patch(f"/api/parts/{part.pk}/", {"replaces": their_part.pk}).status_code == 200
    )
    part.refresh_from_db()
    assert part.replaces is None

    unknown_tag = api_client.post(
        "/api/maintenance-logs/",
        {
            "vehicle": vehicle.pk,
            "service": "Alignment",
            "date": "2026-11-30",
            "mileage": 85500,
            "cost": "120.00",
            "tags": [999999],
        },
    )
    assert unknown_tag.status_code == 400
    assert "tags" in unknown_tag.json()
