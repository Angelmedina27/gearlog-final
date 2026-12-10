from datetime import date
from decimal import Decimal

from rest_framework.authtoken.models import Token

from garage.models import MaintenanceLog, Part, Vehicle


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
    """Authenticate `client` with `user`'s API token."""
    token, _ = Token.objects.get_or_create(user=user)
    client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
    return client
