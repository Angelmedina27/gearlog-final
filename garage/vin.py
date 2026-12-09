"""VIN decoding through the free NHTSA vPIC ``DecodeVinValues`` endpoint.

Isolated from views and forms so it can be unit-tested with the HTTP call mocked.
vPIC answers HTTP 200 even for bad VINs, so success is decided from the body:
the comma-separated ``ErrorCode`` must contain ``0`` and ``ModelYear``, ``Make``
and ``Model`` must all be non-empty. Any failure is returned, never raised, so
the caller can fall back to manual entry.
"""

import json
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from urllib.error import URLError
from urllib.parse import quote
from urllib.request import urlopen

VPIC_URL = "https://vpic.nhtsa.dot.gov/api/vehicles/DecodeVinValues/{vin}?format=json"
TIMEOUT_SECONDS = 5
MANUAL_HINT = "You can enter the details by hand."


@dataclass
class VinDecodeResult:
    ok: bool
    data: dict = field(default_factory=dict)
    error: str = ""


def _failure(reason):
    return VinDecodeResult(ok=False, error=f"{reason} {MANUAL_HINT}")


def _round_displacement(value):
    try:
        litres = Decimal(value).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
    except InvalidOperation:
        return value
    return str(litres)


def _fetch(vin):
    """Return the single vPIC result object, or raise on any transport/format problem."""
    with urlopen(VPIC_URL.format(vin=quote(vin)), timeout=TIMEOUT_SECONDS) as response:
        if response.status != 200:
            raise URLError(f"vPIC returned HTTP {response.status}")
        payload = json.loads(response.read())
    return payload["Results"][0]


def decode_vin(vin):
    """Look up ``vin`` on vPIC and return form-ready vehicle fields."""
    vin = vin.strip().upper()
    try:
        result = _fetch(vin)
    except TimeoutError:
        return _failure("The VIN lookup service took too long to answer.")
    except OSError, ValueError, KeyError, IndexError, TypeError:
        # URLError/HTTPError are OSErrors; bad JSON is a ValueError.
        return _failure("The VIN lookup service could not be reached.")

    values = {key: str(value or "").strip() for key, value in result.items()}
    error_codes = {code.strip() for code in values.get("ErrorCode", "").split(",")}
    if "0" not in error_codes:
        return _failure("That VIN could not be decoded cleanly.")

    year, make, model = values.get("ModelYear"), values.get("Make"), values.get("Model")
    if not (year and make and model) or not year.isdigit():
        return _failure("The VIN lookup did not return a year, make and model.")

    displacement = values.get("DisplacementL", "")
    return VinDecodeResult(
        ok=True,
        data={
            "vin": vin,
            "year": int(year),
            "make": make,
            "model": model,
            "engine_displacement_l": _round_displacement(displacement) if displacement else "",
            "engine_cylinders": values.get("EngineCylinders", ""),
            "engine_model": values.get("EngineModel", ""),
        },
    )
