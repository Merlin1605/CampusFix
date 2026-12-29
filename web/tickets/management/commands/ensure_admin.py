import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Creează contul de administrator din ADMIN_USERNAME / ADMIN_PASSWORD, dacă nu există."

    def handle(self, *args, **options):
        username = os.environ.get("ADMIN_USERNAME", "admin")
        password = os.environ.get("ADMIN_PASSWORD")
        users = get_user_model().objects
        if not password or users.filter(username=username).exists():
            return
        users.create_superuser(username=username, password=password)
        self.stdout.write(f"Administrator creat: {username}")
