from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from tickets.models import Ticket
from tickets.services import enqueue


class Command(BaseCommand):
    help = "Retrimite în coadă pozele rămase neprocesate (sau eșuate, cu --failed)."

    def add_arguments(self, parser):
        parser.add_argument("--failed", action="store_true")
        parser.add_argument("--minutes", type=int, default=10)

    def handle(self, *args, **options):
        states = [Ticket.PhotoState.PENDING] + ([Ticket.PhotoState.FAILED] if options["failed"] else [])
        limit = timezone.now() - timedelta(minutes=options["minutes"])
        sent = sum(enqueue(t) for t in Ticket.objects.filter(photo_state__in=states, created_at__lte=limit))
        self.stdout.write(f"Retrimise: {sent}")
