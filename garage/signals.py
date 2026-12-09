"""Receipt file cleanup. Files are only removed after the database change commits."""

from django.db.models.signals import post_delete, post_save, pre_save
from django.dispatch import receiver

from .models import MaintenanceLog, Part
from .receipts import delete_receipt_on_commit


@receiver(post_delete, sender=Part)
@receiver(post_delete, sender=MaintenanceLog)
def remove_receipt_after_delete(sender, instance, **kwargs):
    """Fires for direct and cascaded deletes alike (e.g. deleting a vehicle)."""
    delete_receipt_on_commit(instance.receipt)


@receiver(pre_save, sender=Part)
@receiver(pre_save, sender=MaintenanceLog)
def remember_previous_receipt(sender, instance, update_fields=None, **kwargs):
    """Note the stored receipt before a save that may replace or clear it."""
    instance._previous_receipt = None
    if instance.pk is None or (update_fields is not None and "receipt" not in update_fields):
        return
    previous = sender.objects.filter(pk=instance.pk).first()
    if previous and previous.receipt and previous.receipt.name != instance.receipt.name:
        instance._previous_receipt = previous.receipt


@receiver(post_save, sender=Part)
@receiver(post_save, sender=MaintenanceLog)
def remove_replaced_receipt(sender, instance, **kwargs):
    """The save succeeded: drop the replaced or cleared file once it commits."""
    previous = getattr(instance, "_previous_receipt", None)
    if previous:
        instance._previous_receipt = None
        delete_receipt_on_commit(previous)
