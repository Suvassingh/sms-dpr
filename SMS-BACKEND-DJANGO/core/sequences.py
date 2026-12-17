import random
import string
import time
from datetime import datetime, timezone
from django.db import transaction


def generate_otp() -> str:
    return str(random.randint(100000, 999999))


def generate_password() -> str:
    chars = string.ascii_lowercase + string.digits
    return "".join(random.choices(chars, k=6)) + "A1!"


def next_sequence(school, key: str) -> int:
    from apps.accounts.models import SchoolCounter

    with transaction.atomic():
        counter, _created = SchoolCounter.objects.select_for_update().get_or_create(
            school=school,
            key=key,
            defaults={"value": 0},
        )
        counter.value += 1
        counter.save(update_fields=["value"])
        return counter.value


def generate_school_code() -> str:
    from apps.accounts.models import School

    year = datetime.now(timezone.utc).year
    count = School.objects.count() + 1
    code = f"SCH-{year}-{count:04d}"
    while School.objects.filter(school_code=code).exists():
        count += 1
        code = f"SCH-{year}-{count:04d}"
    return code


def generate_teacher_id(school) -> str:
    year = datetime.now(timezone.utc).year
    seq = next_sequence(school, f"teacher:{year}")
    return f"TCH-{year}-{seq:04d}"


def generate_student_id(school) -> str:
    year = datetime.now(timezone.utc).year
    seq = next_sequence(school, f"student:{year}")
    return f"STU-{year}-{seq:04d}"


def generate_receipt_no(school) -> str:
    seq = next_sequence(school, "receipt")
    ms = int(time.time() * 1000)
    return f"RCP-{ms}-{seq:04d}"
