"""Logica de business, separată de HTTP."""
import logging
import uuid

from django.db import transaction

from . import storage
from .models import StatusChange, Ticket

logger = logging.getLogger("campusfix")


class InvalidTransition(Exception):
    pass


def create_ticket(form, author):
    """Poză în Blob Storage -> rând în PostgreSQL -> mesaj în coadă, exact în ordinea asta.

    Astfel un rând din baza de date nu indică niciodată spre o poză inexistentă.
    """
    blob_name = f"{uuid.uuid4().hex}.{form.photo_extension}"  # numele original nu e folosit niciodată
    storage.upload_photo(blob_name, form.cleaned_data["photo"], form.photo_content_type)
    try:
        with transaction.atomic():
            ticket = form.save(commit=False)
            ticket.author = author
            ticket.photo_blob = blob_name
            ticket.save()
            StatusChange.objects.create(ticket=ticket, status=ticket.status, changed_by=author)
    except Exception:
        try:
            storage.delete_photo(blob_name)
        except Exception:
            logger.exception("orphan_blob blob=%s", blob_name)
        raise
    logger.info("ticket_created ticket_id=%s category=%s", ticket.pk, ticket.category)
    enqueue(ticket)
    return ticket


def enqueue(ticket):
    """Dacă coada nu răspunde, sesizarea rămâne salvată; `requeue_pending` o reia."""
    try:
        storage.enqueue_photo(ticket.pk, ticket.photo_blob)
        return True
    except Exception:
        logger.exception("enqueue_failed ticket_id=%s", ticket.pk)
        return False


def change_status(ticket_id, new_status, user, comment=""):
    with transaction.atomic():
        # Lock pe rând: doi administratori nu pot face simultan aceeași trecere.
        ticket = Ticket.objects.select_for_update().get(pk=ticket_id)
        old = ticket.status
        if new_status not in Ticket.TRANSITIONS[old]:
            raise InvalidTransition(
                f"Nu se poate trece din „{ticket.get_status_display()}” în „{Ticket.Status(new_status).label}”."
            )
        ticket.status = new_status
        # update_fields: nu suprascriem coloanele scrise între timp de Azure Function.
        ticket.save(update_fields=["status", "updated_at"])
        StatusChange.objects.create(ticket=ticket, status=new_status, comment=comment, changed_by=user)
    logger.info("status_changed ticket_id=%s from=%s to=%s", ticket.pk, old, new_status)
    return ticket
