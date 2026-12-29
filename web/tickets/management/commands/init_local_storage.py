from azure.core.exceptions import ResourceExistsError
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from tickets import storage


class Command(BaseCommand):
    help = "Creează containerele și coada în Azurite. În Azure le creează Terraform."

    def handle(self, *args, **options):
        if not settings.AZURE_STORAGE_CONNECTION_STRING:
            raise CommandError("Comanda e doar pentru mediul local (Azurite).")
        for create in (
            lambda: storage._blobs().create_container(settings.PHOTOS_CONTAINER),
            lambda: storage._blobs().create_container(settings.THUMBNAILS_CONTAINER),
            lambda: storage._queue().create_queue(),
        ):
            try:
                create()
            except ResourceExistsError:
                pass
