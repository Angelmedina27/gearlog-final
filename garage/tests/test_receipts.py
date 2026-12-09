from decimal import Decimal
from pathlib import Path

import pytest
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import transaction
from django.urls import reverse

from garage.forms import PartForm
from garage.models import MaintenanceLog, Part, Vehicle
from garage.receipts import MAX_RECEIPT_SIZE

User = get_user_model()

PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
PDF_BYTES = b"%PDF-1.7\n%fake but well-formed header\n"


@pytest.fixture(autouse=True)
def temp_media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path / "media"
    return settings.MEDIA_ROOT


def part_form(receipt):
    data = {"name": "Coilovers", "price": "900.00", "date": "2026-12-01", "notes": ""}
    return PartForm(data, {"receipt": receipt})


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("filename", "content", "accepted"),
    [
        ("invoice.png", PNG_BYTES, True),
        ("invoice.PDF", PDF_BYTES, True),
        ("invoice.pdf", b"just some text pretending to be a PDF", False),  # content mismatch
        ("invoice.png", PDF_BYTES, False),  # a PDF wearing a .png name
        ("setup.exe", b"MZ\x90\x00", False),  # unsupported type
        ("invoice.pdf", b"%PDF-1.7\n" + b"0" * MAX_RECEIPT_SIZE, False),  # too big
    ],
)
def test_receipt_validation_checks_extension_content_and_size(filename, content, accepted):
    form = part_form(SimpleUploadedFile(filename, content))

    assert form.is_valid() is accepted, form.errors
    if not accepted:
        assert form.errors["receipt"], "a rejected receipt explains why"


@pytest.fixture
def owner(db):
    return User.objects.create_user(username="wrxowner", password="brake-fluid-2026")


@pytest.fixture
def stranger(db):
    return User.objects.create_user(username="nosy", password="not-my-car-2026")


@pytest.fixture
def vehicle(owner):
    return Vehicle.objects.create(
        owner=owner, vin="1HGCM82693A004176", year=2003, make="HONDA", model="Accord"
    )


@pytest.mark.parametrize("kind", ["part", "maintenance"])
def test_only_the_owner_can_open_a_receipt(client, owner, stranger, vehicle, kind):
    if kind == "part":
        record = Part.objects.create(
            vehicle=vehicle,
            name="Coilovers",
            price=Decimal("900.00"),
            receipt=SimpleUploadedFile("coilovers.pdf", PDF_BYTES),
        )
        bare = Part.objects.create(vehicle=vehicle, name="Intake", price=Decimal("250.00"))
    else:
        record = MaintenanceLog.objects.create(
            vehicle=vehicle,
            service="Oil change",
            mileage=84210,
            cost=Decimal("59.99"),
            receipt=SimpleUploadedFile("oil.pdf", PDF_BYTES),
        )
        bare = MaintenanceLog.objects.create(
            vehicle=vehicle, service="Tire rotation", mileage=84300, cost=Decimal("20.00")
        )
    url = reverse(f"garage:{kind}_receipt", args=[record.pk])

    anonymous = client.get(url)
    assert anonymous.status_code == 302
    assert reverse("accounts:login") in anonymous["Location"]

    client.force_login(owner)
    response = client.get(url)
    assert response.status_code == 200
    assert b"".join(response.streaming_content) == PDF_BYTES
    assert response["Content-Type"] == "application/pdf"
    assert response["X-Content-Type-Options"] == "nosniff"

    no_receipt = client.get(reverse(f"garage:{kind}_receipt", args=[bare.pk]))
    assert no_receipt.status_code == 404, "a record without a receipt has nothing to serve"

    client.force_login(stranger)
    assert client.get(url).status_code == 404, "another user's receipt does not exist for them"


class Boom(Exception):
    pass


def test_receipt_files_are_removed_only_after_the_delete_is_committed(
    client, owner, vehicle, django_capture_on_commit_callbacks
):
    part = Part.objects.create(
        vehicle=vehicle,
        name="Coilovers",
        price=Decimal("900.00"),
        receipt=SimpleUploadedFile("coilovers.pdf", PDF_BYTES),
    )
    log = MaintenanceLog.objects.create(
        vehicle=vehicle,
        service="Oil change",
        mileage=84210,
        cost=Decimal("59.99"),
        receipt=SimpleUploadedFile("oil.png", PNG_BYTES),
    )
    files = [Path(part.receipt.path), Path(log.receipt.path)]
    vehicle_pk = vehicle.pk  # delete() clears the in-memory pk, even when rolled back
    assert all(f.exists() for f in files)

    # A delete that is rolled back keeps the rows and the files.
    with django_capture_on_commit_callbacks(execute=True):
        with pytest.raises(Boom), transaction.atomic():
            vehicle.delete()
            raise Boom
    assert Vehicle.objects.filter(pk=vehicle_pk).exists()
    assert all(f.exists() for f in files), "a rolled-back delete must not lose receipts"

    # Deleting the vehicle (cascading to its part and log) removes both files once committed.
    client.force_login(owner)
    with django_capture_on_commit_callbacks(execute=True):
        client.post(reverse("garage:vehicle_delete", args=[vehicle_pk]))
    assert not Vehicle.objects.filter(pk=vehicle_pk).exists()
    assert not any(f.exists() for f in files), "cascaded deletes clean up their receipt files"


# --- Uploading, replacing, clearing and listing receipts through the web pages ---


def part_post(**extra):
    return {"name": "Coilovers", "price": "900.00", "date": "2026-12-01", "notes": "", **extra}


def log_post(**extra):
    data = {"service": "Oil change", "date": "2026-11-02", "mileage": "84210", "cost": "59.99"}
    return {**data, "notes": "", **extra}


def test_upload_on_create_is_linked_only_through_the_protected_view(client, owner, vehicle):
    client.force_login(owner)
    client.post(
        reverse("garage:part_create", args=[vehicle.pk]),
        part_post(receipt=SimpleUploadedFile("coilovers.pdf", PDF_BYTES)),
    )
    part = Part.objects.get(vehicle=vehicle)
    assert part.receipt and Path(part.receipt.path).read_bytes() == PDF_BYTES

    client.post(
        reverse("garage:maintenance_create", args=[vehicle.pk]),
        log_post(receipt=SimpleUploadedFile("oil.png", PNG_BYTES)),
    )
    log = MaintenanceLog.objects.get(vehicle=vehicle)
    assert log.receipt

    page = client.get(reverse("garage:vehicle_detail", args=[vehicle.pk])).content.decode()
    assert reverse("garage:part_receipt", args=[part.pk]) in page
    assert reverse("garage:maintenance_receipt", args=[log.pk]) in page
    assert part.receipt.name not in page, "the raw storage path is never linked"


def test_a_rejected_upload_saves_nothing_and_shows_the_reason(client, owner, vehicle):
    client.force_login(owner)
    response = client.post(
        reverse("garage:part_create", args=[vehicle.pk]),
        part_post(receipt=SimpleUploadedFile("invoice.pdf", b"not really a pdf")),
    )
    assert response.status_code == 200
    assert "contents don&#x27;t match its name" in response.content.decode()
    assert not Part.objects.exists()
    assert not (Path(settings.MEDIA_ROOT) / "receipts").exists()


@pytest.mark.parametrize("kind", ["part", "maintenance"])
def test_replacing_or_clearing_a_receipt_deletes_the_old_file(
    client, owner, vehicle, kind, django_capture_on_commit_callbacks
):
    if kind == "part":
        record = Part.objects.create(
            vehicle=vehicle,
            name="Coilovers",
            price=Decimal("900.00"),
            receipt=SimpleUploadedFile("first.pdf", PDF_BYTES),
        )
        post = part_post
        edit_url = reverse("garage:part_edit", args=[record.pk])
    else:
        record = MaintenanceLog.objects.create(
            vehicle=vehicle,
            service="Oil change",
            mileage=84210,
            cost=Decimal("59.99"),
            receipt=SimpleUploadedFile("first.pdf", PDF_BYTES),
        )
        post = log_post
        edit_url = reverse("garage:maintenance_edit", args=[record.pk])
    first = Path(record.receipt.path)
    client.force_login(owner)

    # Editing other fields keeps the receipt.
    with django_capture_on_commit_callbacks(execute=True):
        client.post(edit_url, post(notes="edited"))
    record.refresh_from_db()
    assert record.notes == "edited" and Path(record.receipt.path) == first and first.exists()

    # Uploading a new file replaces the old one.
    with django_capture_on_commit_callbacks(execute=True):
        client.post(edit_url, post(receipt=SimpleUploadedFile("second.png", PNG_BYTES)))
    record.refresh_from_db()
    second = Path(record.receipt.path)
    assert second.name == "second.png" and second.exists()
    assert not first.exists(), "the replaced file is removed"

    # Ticking "Remove receipt" clears it and removes the file.
    with django_capture_on_commit_callbacks(execute=True):
        client.post(edit_url, post(**{"receipt-clear": "on"}))
    record.refresh_from_db()
    assert not record.receipt
    assert not second.exists(), "the cleared file is removed"


def test_status_change_keeps_the_receipt(vehicle, django_capture_on_commit_callbacks):
    part = Part.objects.create(
        vehicle=vehicle,
        name="Coilovers",
        price=Decimal("900.00"),
        receipt=SimpleUploadedFile("coilovers.pdf", PDF_BYTES),
    )
    with django_capture_on_commit_callbacks(execute=True):
        part.change_status(Part.Status.ORDERED)
    assert Path(part.receipt.path).exists()


def test_deleting_a_single_part_or_log_removes_its_file(
    client, owner, vehicle, django_capture_on_commit_callbacks
):
    part = Part.objects.create(
        vehicle=vehicle,
        name="Coilovers",
        price=Decimal("900.00"),
        receipt=SimpleUploadedFile("coilovers.pdf", PDF_BYTES),
    )
    log = MaintenanceLog.objects.create(
        vehicle=vehicle,
        service="Oil change",
        mileage=84210,
        cost=Decimal("59.99"),
        receipt=SimpleUploadedFile("oil.png", PNG_BYTES),
    )
    part_file, log_file = Path(part.receipt.path), Path(log.receipt.path)
    client.force_login(owner)

    assert (
        "coilovers.pdf"
        in client.get(reverse("garage:part_delete", args=[part.pk])).content.decode()
    )
    with django_capture_on_commit_callbacks(execute=True):
        client.post(reverse("garage:part_delete", args=[part.pk]))
    assert not part_file.exists() and log_file.exists()

    with django_capture_on_commit_callbacks(execute=True):
        client.post(reverse("garage:maintenance_delete", args=[log.pk]))
    assert not log_file.exists()


def test_vehicle_delete_page_counts_what_will_be_removed(client, owner, vehicle):
    Part.objects.create(
        vehicle=vehicle,
        name="Coilovers",
        price=Decimal("900.00"),
        receipt=SimpleUploadedFile("coilovers.pdf", PDF_BYTES),
    )
    Part.objects.create(vehicle=vehicle, name="Intake", price=Decimal("250.00"))
    MaintenanceLog.objects.create(
        vehicle=vehicle,
        service="Oil change",
        mileage=84210,
        cost=Decimal("59.99"),
        receipt=SimpleUploadedFile("oil.png", PNG_BYTES),
    )
    client.force_login(owner)

    page = client.get(reverse("garage:vehicle_delete", args=[vehicle.pk])).content.decode()
    assert "2 parts" in page
    assert "1 maintenance log<" in page
    assert "2 receipt files" in page
