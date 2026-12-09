"""Receipt files: validation, storage paths and cleanup.

Receipts are never linked from a public media URL; they are served only through the
ownership-checked receipt views in garage.views.
"""

from pathlib import Path
from uuid import uuid4

from django.core.exceptions import ValidationError
from django.db import transaction

MAX_RECEIPT_SIZE = 5 * 1024 * 1024  # 5 MB


def _is_jpeg(head):
    return head.startswith(b"\xff\xd8\xff")


def _is_png(head):
    return head.startswith(b"\x89PNG\r\n\x1a\n")


def _is_gif(head):
    return head[:6] in (b"GIF87a", b"GIF89a")


def _is_webp(head):
    return head[:4] == b"RIFF" and head[8:12] == b"WEBP"


def _is_pdf(head):
    return head.startswith(b"%PDF-")


# Allowed extension -> check on the file's first bytes.
CONTENT_CHECKS = {
    ".jpg": _is_jpeg,
    ".jpeg": _is_jpeg,
    ".png": _is_png,
    ".gif": _is_gif,
    ".webp": _is_webp,
    ".pdf": _is_pdf,
}


def receipt_upload_to(instance, filename):
    """receipts/<model>/<random>/<original name>: unguessable, and keeps the original name."""
    folder = instance._meta.model_name
    return f"receipts/{folder}/{uuid4().hex}/{Path(filename).name}"


def validate_receipt(file):
    """Accept only images and PDFs (checked by extension and content) up to MAX_RECEIPT_SIZE."""
    if getattr(file, "_committed", False):
        return  # already stored: it was validated when it was uploaded

    extension = Path(file.name).suffix.lower()
    check = CONTENT_CHECKS.get(extension)
    if check is None:
        raise ValidationError(
            "Receipts must be an image (JPG, PNG, GIF, WEBP) or a PDF.", code="receipt_type"
        )
    if file.size > MAX_RECEIPT_SIZE:
        raise ValidationError(
            f"Receipts can be at most {MAX_RECEIPT_SIZE // (1024 * 1024)} MB.", code="receipt_size"
        )
    file.seek(0)
    head = file.read(16)
    file.seek(0)
    if not check(head):
        raise ValidationError(
            f"This file isn't a real {extension[1:].upper()}: its contents don't match its name.",
            code="receipt_content",
        )


def delete_receipt_on_commit(field_file):
    """Remove a stored receipt once the current transaction commits.

    If the transaction rolls back, the callback is discarded and the file is kept.
    """
    name, storage = field_file.name, field_file.storage
    if not name:
        return

    def remove():
        storage.delete(name)
        # Each receipt lives in its own random folder; tidy it up once empty.
        try:
            Path(storage.path(name)).parent.rmdir()
        except NotImplementedError, OSError:
            pass

    transaction.on_commit(remove)
