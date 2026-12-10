import importlib.util
import io
from decimal import Decimal
from pathlib import Path

import pytest

from garage.models import Part, Vehicle

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "api_demo.py"


@pytest.fixture
def demo():
    spec = importlib.util.spec_from_file_location("api_demo", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.django_db(transaction=True)
def test_demo_script_runs_end_to_end_against_a_live_server(demo, live_server, owner):
    vehicle = Vehicle.objects.create(
        owner=owner,
        vin="1HGCM82693A004176",
        year=2003,
        make="HONDA",
        model="Accord",
        budget=Decimal("1000.00"),
    )
    Part.objects.create(
        vehicle=vehicle, name="Exhaust", price=Decimal("700.00"), status=Part.Status.INSTALLED
    )

    client = demo.GearLogClient(live_server.url)
    client.login("wrxowner", "brake-fluid-2026")
    out = io.StringIO()
    part = demo.run(client, part_name="Coilovers", price="400.00", out=out)

    text = out.getvalue()
    assert f"#{vehicle.pk}  2003 HONDA Accord  VIN 1HGCM82693A004176" in text
    assert "Changed status: ordered" in text
    assert "Disallowed change rejected as expected (HTTP 400)" in text
    assert "Committed      $400.00" in text
    assert "Available now  -$100.00" in text
    assert Part.objects.get(pk=part["id"]).status == Part.Status.ORDERED

    with pytest.raises(demo.ApiError) as exc:
        demo.GearLogClient(live_server.url).login("wrxowner", "wrong")
    assert exc.value.status == 400
