import json
from unittest import mock
from urllib.error import HTTPError, URLError

import pytest
from django.urls import reverse

from garage import vin as vin_service
from garage.models import Vehicle

CLEAN_VIN = "1HGCM82693A004176"


def vpic_payload(**values):
    """A trimmed DecodeVinValues body: one flat object, every value a string."""
    result = {
        "ErrorCode": "0",
        "ErrorText": "0 - VIN decoded clean. Check Digit (9th position) is correct",
        "ModelYear": "2003",
        "Make": "HONDA",
        "Model": "Accord",
        "DisplacementL": "2.998832712",
        "EngineCylinders": "6",
        "EngineModel": "J30A4",
        "VIN": CLEAN_VIN,
    }
    result.update(values)
    return {"Count": 154, "Message": "Results returned successfully", "Results": [result]}


def fake_response(payload, status=200):
    response = mock.MagicMock()
    response.status = status
    response.read.return_value = json.dumps(payload).encode()
    response.__enter__.return_value = response
    return response


def test_clean_decode_returns_mapped_vehicle_fields():
    with mock.patch.object(
        vin_service, "urlopen", return_value=fake_response(vpic_payload())
    ) as urlopen:
        result = vin_service.decode_vin(CLEAN_VIN.lower())

    assert result.ok
    assert result.error == ""
    assert result.data == {
        "vin": CLEAN_VIN,
        "year": 2003,
        "make": "HONDA",
        "model": "Accord",
        "engine_displacement_l": "3.0",
        "engine_cylinders": "6",
        "engine_model": "J30A4",
    }
    requested_url = urlopen.call_args.args[0]
    assert f"/DecodeVinValues/{CLEAN_VIN}" in requested_url
    assert "format=json" in requested_url
    assert urlopen.call_args.kwargs["timeout"] == 5


BAD_CHECK_DIGIT = vpic_payload(
    VIN="1HGCM82633A004176",
    ErrorCode="1",
    ErrorText="1 - Check Digit (9th position) does not calculate properly",
)
JUNK = vpic_payload(VIN="ABC", ErrorCode="6,7,11", ModelYear="", Make="", Model="", EngineModel="")


@pytest.mark.parametrize(
    "urlopen_behaviour",
    [
        pytest.param({"return_value": fake_response(BAD_CHECK_DIGIT)}, id="error-code-1"),
        pytest.param({"return_value": fake_response(JUNK)}, id="junk-vin-6-7-11"),
        pytest.param({"return_value": fake_response(vpic_payload(Model=""))}, id="empty-model"),
        pytest.param({"return_value": fake_response(vpic_payload(ModelYear=" "))}, id="blank-year"),
        pytest.param({"return_value": fake_response(vpic_payload(), status=503)}, id="non-200"),
        pytest.param(
            {"side_effect": HTTPError("url", 500, "Server Error", {}, None)}, id="http-error"
        ),
        pytest.param({"side_effect": TimeoutError("timed out")}, id="timeout"),
        pytest.param({"side_effect": URLError("no route to host")}, id="network-error"),
        pytest.param({"return_value": fake_response({"Results": []})}, id="no-results"),
    ],
)
def test_failed_lookup_returns_failure_with_message_and_never_raises(urlopen_behaviour):
    with mock.patch.object(vin_service, "urlopen", **urlopen_behaviour):
        result = vin_service.decode_vin(CLEAN_VIN)

    assert not result.ok
    assert result.data == {}
    assert "enter the details by hand" in result.error


def test_decode_view_fills_editable_form_fragment_and_saves_nothing(client, django_user_model):
    url = reverse("garage:vehicle_decode_vin")
    typed = {"vin": CLEAN_VIN.lower(), "nickname": "Daily", "budget": ""}

    anonymous = client.post(url, typed)
    assert anonymous.status_code == 302
    assert anonymous.url.startswith(reverse("accounts:login"))

    client.force_login(django_user_model.objects.create_user(username="decoder", password="x-pw-1"))

    with mock.patch.object(vin_service, "urlopen", return_value=fake_response(vpic_payload())):
        decoded = client.post(url, typed, HTTP_HX_REQUEST="true")
    body = decoded.content.decode()
    assert decoded.status_code == 200
    assert "<html" not in body  # a fragment, not a full page
    for expected in [CLEAN_VIN, "2003", "HONDA", "Accord", "3.0", "J30A4", "Daily"]:
        assert f'value="{expected}"' in body  # filled into editable inputs

    with mock.patch.object(vin_service, "urlopen", side_effect=TimeoutError("timed out")):
        failed = client.post(url, typed, HTTP_HX_REQUEST="true")
    body = failed.content.decode()
    assert failed.status_code == 200
    assert "enter the details by hand" in body
    assert f'value="{CLEAN_VIN}"' in body  # the typed VIN is kept
    assert 'name="make"' in body  # manual fields are still there

    assert not Vehicle.objects.exists()


def test_decode_view_skips_lookup_for_malformed_vin(client, django_user_model):
    client.force_login(django_user_model.objects.create_user(username="typo", password="x-pw-1"))
    with mock.patch.object(vin_service, "urlopen") as urlopen:
        response = client.post(reverse("garage:vehicle_decode_vin"), {"vin": "1HGCM8269"})
    assert not urlopen.called
    assert "enter the details by hand" in response.content.decode()


def test_decode_view_rejects_get(client, django_user_model):
    client.force_login(django_user_model.objects.create_user(username="getter", password="x-pw-1"))
    assert client.get(reverse("garage:vehicle_decode_vin")).status_code == 405
