import json
from django.core.management.base import BaseCommand, CommandError
from apps.accounts.models import School
from core.backup import restore_tenant_from_dict


class Command(BaseCommand):
    help = "Restore a tenant school's logical snapshot from a JSON backup file."

    def add_arguments(self, parser):
        parser.add_argument("--input", required=True, help="Input JSON backup file path")
        parser.add_argument("--school-code", required=False, help="Optional target school code override")

    def handle(self, *args, **options):
        try:
            with open(options["input"], "r", encoding="utf-8") as fh:
                payload = json.load(fh)
        except Exception as exc:
            raise CommandError(f"Could not read backup file: {exc}")

        target_school = None
        if options.get("school_code"):
            target_school = School.objects.filter(school_code=options["school_code"]).first()
            if not target_school:
                raise CommandError(f"Target school '{options['school_code']}' not found.")

        summary = restore_tenant_from_dict(payload, target_school=target_school)
        self.stdout.write(self.style.SUCCESS(f"Restored backup into {summary['schoolCode']}: {summary['restored']}"))
