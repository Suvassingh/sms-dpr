import json
from django.core.management.base import BaseCommand, CommandError
from apps.accounts.models import School
from core.backup import build_tenant_backup_dict


class Command(BaseCommand):
    help = "Export a tenant school's logical snapshot to a JSON backup file."

    def add_arguments(self, parser):
        parser.add_argument("--school-code", required=True, help="School code (e.g. SCH-2026-0001)")
        parser.add_argument("--output", required=True, help="Output JSON file path")

    def handle(self, *args, **options):
        school = School.objects.filter(school_code=options["school_code"]).first()
        if not school:
            raise CommandError(f"School with code '{options['school_code']}' not found.")
        payload = build_tenant_backup_dict(school)
        with open(options["output"], "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2, default=str)
        self.stdout.write(self.style.SUCCESS(f"Backed up {school.school_name} ({school.school_code}) -> {options['output']}"))
