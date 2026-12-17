from django.core.management.base import BaseCommand
from django.db import transaction
from apps.accounts.management.commands.seed import wipe_all_data


class Command(BaseCommand):
    help = "Delete all SMS data from the database."

    def handle(self, *args, **options):
        with transaction.atomic():
            wipe_all_data()
        self.stdout.write(self.style.SUCCESS("All SMS data wiped successfully."))
