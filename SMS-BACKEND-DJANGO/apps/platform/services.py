import re
from django.db import transaction
from django.utils import timezone
from apps.academics.models import SchoolPeriod, Subject
from apps.accounts.models import SchoolClass, SchoolSettings

RESERVED_SUBDOMAINS = {
    "www",
    "api",
    "admin",
    "platform",
    "app",
    "mail",
    "smtp",
    "ftp",
    "localhost",
    "static",
    "uploads",
    "cdn",
    "docs",
}

SUBDOMAIN_RE = re.compile(r"^[a-z0-9]([a-z0-9-]{1,61}[a-z0-9])?$")
DOMAIN_RE = re.compile(r"^([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,}$")

STANDARD_SCHOOL_TEMPLATES = [
    {
        "name": "Primary School (Grades 1–5)",
        "description": "Classes 1-A to 5-A, core primary subjects, 6 daily periods with lunch break, percentage grading.",
        "default_classes": [{"name": str(i), "section": "A"} for i in range(1, 6)],
        "default_subjects": [
            {"name": "English", "code": "ENG"},
            {"name": "Mathematics", "code": "MATH"},
            {"name": "Environmental Science", "code": "EVS"},
            {"name": "Nepali / Hindi", "code": "LANG"},
            {"name": "Art & Craft", "code": "ART"},
        ],
        "default_periods": [
            {"label": "Period 1", "startTime": "09:00", "endTime": "09:40", "isBreak": False},
            {"label": "Period 2", "startTime": "09:40", "endTime": "10:20", "isBreak": False},
            {"label": "Period 3", "startTime": "10:20", "endTime": "11:00", "isBreak": False},
            {"label": "Lunch Break", "startTime": "11:00", "endTime": "11:30", "isBreak": True},
            {"label": "Period 4", "startTime": "11:30", "endTime": "12:10", "isBreak": False},
            {"label": "Period 5", "startTime": "12:10", "endTime": "12:50", "isBreak": False},
            {"label": "Period 6", "startTime": "12:50", "endTime": "13:30", "isBreak": False},
        ],
        "default_grading": "percentage",
    },
    {
        "name": "Secondary High School (Grades 1–10)",
        "description": "Classes 1-A to 10-A, standard secondary subjects, 7 periods with break, GPA grading.",
        "default_classes": [{"name": str(i), "section": "A"} for i in range(1, 11)],
        "default_subjects": [
            {"name": "Mathematics", "code": "MATH"},
            {"name": "Science", "code": "SCI"},
            {"name": "English", "code": "ENG"},
            {"name": "Social Studies", "code": "SOC"},
            {"name": "Computer Science", "code": "CS"},
            {"name": "Nepali / Hindi", "code": "LANG"},
        ],
        "default_periods": [
            {"label": "Period 1", "startTime": "08:30", "endTime": "09:15", "isBreak": False},
            {"label": "Period 2", "startTime": "09:15", "endTime": "10:00", "isBreak": False},
            {"label": "Period 3", "startTime": "10:00", "endTime": "10:45", "isBreak": False},
            {"label": "Break", "startTime": "10:45", "endTime": "11:15", "isBreak": True},
            {"label": "Period 4", "startTime": "11:15", "endTime": "12:00", "isBreak": False},
            {"label": "Period 5", "startTime": "12:00", "endTime": "12:45", "isBreak": False},
            {"label": "Period 6", "startTime": "12:45", "endTime": "13:30", "isBreak": False},
            {"label": "Period 7", "startTime": "13:30", "endTime": "14:15", "isBreak": False},
        ],
        "default_grading": "gpa",
    },
    {
        "name": "K–12 Higher Secondary (CBSE / NEB)",
        "description": "Full Grades 1-A to 12-A with STEM & Humanities subjects and 8 periods.",
        "default_classes": [{"name": str(i), "section": "A"} for i in range(1, 13)],
        "default_subjects": [
            {"name": "Physics", "code": "PHY"},
            {"name": "Chemistry", "code": "CHEM"},
            {"name": "Mathematics", "code": "MATH"},
            {"name": "Biology", "code": "BIO"},
            {"name": "English", "code": "ENG"},
            {"name": "Computer Science", "code": "CS"},
            {"name": "Economics", "code": "ECO"},
        ],
        "default_periods": [
            {"label": "Period 1", "startTime": "08:00", "endTime": "08:45", "isBreak": False},
            {"label": "Period 2", "startTime": "08:45", "endTime": "09:30", "isBreak": False},
            {"label": "Period 3", "startTime": "09:30", "endTime": "10:15", "isBreak": False},
            {"label": "Period 4", "startTime": "10:15", "endTime": "11:00", "isBreak": False},
            {"label": "Lunch Break", "startTime": "11:00", "endTime": "11:30", "isBreak": True},
            {"label": "Period 5", "startTime": "11:30", "endTime": "12:15", "isBreak": False},
            {"label": "Period 6", "startTime": "12:15", "endTime": "13:00", "isBreak": False},
            {"label": "Period 7", "startTime": "13:00", "endTime": "13:45", "isBreak": False},
            {"label": "Period 8", "startTime": "13:45", "endTime": "14:30", "isBreak": False},
        ],
        "default_grading": "percentage",
    },
    {
        "name": "Pre-School & Montessori",
        "description": "Nursery, LKG, UKG with activity subjects, 4 short sessions + snack break, letter grading.",
        "default_classes": [
            {"name": "Nursery", "section": "A"},
            {"name": "LKG", "section": "A"},
            {"name": "UKG", "section": "A"},
        ],
        "default_subjects": [
            {"name": "Phonics & Rhymes", "code": "PHON"},
            {"name": "Numbers & Play", "code": "NUM"},
            {"name": "Drawing & Motor Skills", "code": "ART"},
            {"name": "Story Time", "code": "STOR"},
        ],
        "default_periods": [
            {"label": "Circle Time", "startTime": "09:30", "endTime": "10:10", "isBreak": False},
            {"label": "Activity 1", "startTime": "10:10", "endTime": "10:50", "isBreak": False},
            {"label": "Snack Break", "startTime": "10:50", "endTime": "11:20", "isBreak": True},
            {"label": "Activity 2", "startTime": "11:20", "endTime": "12:00", "isBreak": False},
            {"label": "Play & Story", "startTime": "12:00", "endTime": "12:40", "isBreak": False},
        ],
        "default_grading": "letter",
    },
]


def ensure_default_school_templates() -> int:
    from apps.platform.models import SchoolTemplate

    created_count = 0
    for item in STANDARD_SCHOOL_TEMPLATES:
        _, created = SchoolTemplate.objects.get_or_create(name=item["name"], defaults=item)
        if created:
            created_count += 1
    return created_count


def normalize_custom_domain(raw: str | None) -> str | None:
    if raw is None:
        return None
    val = str(raw).strip().lower()
    if not val:
        return None
    if "://" in val:
        val = val.split("://", 1)[1]
    val = val.split("/", 1)[0].split(":", 1)[0].strip().rstrip(".")
    return val or None


def normalize_subdomain(raw: str | None) -> str | None:
    if raw is None:
        return None
    val = str(raw).strip().lower()
    if not val:
        return None
    if "://" in val:
        val = val.split("://", 1)[1]
    val = val.split("/", 1)[0].split(":", 1)[0].split(".", 1)[0].strip()
    return val or None


def validate_and_normalize_domains(
    school=None,
    subdomain_raw=None,
    custom_domain_raw=None,
    check_sub: bool = False,
    check_cd: bool = False,
) -> tuple[str | None, str | None, str | None]:
    from apps.accounts.models import School

    clean_sub = normalize_subdomain(subdomain_raw) if check_sub else (school.subdomain if school else None)
    clean_cd = normalize_custom_domain(custom_domain_raw) if check_cd else (school.custom_domain if school else None)

    if check_sub and clean_sub is not None:
        if len(clean_sub) < 3 or len(clean_sub) > 63 or not SUBDOMAIN_RE.match(clean_sub):
            return clean_sub, clean_cd, "Subdomain must be 3–63 characters using lowercase letters, numbers, or hyphens."
        if clean_sub in RESERVED_SUBDOMAINS:
            return clean_sub, clean_cd, f"Subdomain '{clean_sub}' is reserved."
        qs = School.objects.filter(subdomain__iexact=clean_sub)
        if school is not None:
            qs = qs.exclude(id=school.id)
        if qs.exists():
            return clean_sub, clean_cd, "Subdomain is already taken by another school."

    if check_cd and clean_cd is not None:
        if not DOMAIN_RE.match(clean_cd):
            return clean_sub, clean_cd, "Custom domain must be a valid hostname (e.g. portal.yourschool.edu)."
        qs = School.objects.filter(custom_domain__iexact=clean_cd)
        if school is not None:
            qs = qs.exclude(id=school.id)
        if qs.exists():
            return clean_sub, clean_cd, "Custom domain is already taken by another school."

    return clean_sub, clean_cd, None


def provision_school_from_template(school, template) -> dict:
    from apps.platform.models import TenantCustomization

    classes_count = 0
    subjects_count = 0
    periods_count = 0

    with transaction.atomic():
        for cls in template.default_classes or []:
            name = (cls.get("name") or "").strip()
            section = (cls.get("section") or "A").strip().upper()
            if name:
                SchoolClass.objects.get_or_create(
                    school=school,
                    name=name,
                    section=section,
                    defaults={"room": cls.get("room", "")},
                )
                classes_count += 1

        for subj in template.default_subjects or []:
            name = (subj.get("name") or "").strip()
            code = (subj.get("code") or name[:4]).strip().upper()
            if name and code:
                Subject.objects.get_or_create(
                    school=school,
                    code=code,
                    defaults={"name": name, "description": subj.get("description", "")},
                )
                subjects_count += 1

        if not SchoolPeriod.objects.filter(school=school).exists():
            num = 1
            for idx, p in enumerate(template.default_periods or [], start=1):
                is_brk = bool(p.get("isBreak", False))
                SchoolPeriod.objects.create(
                    school=school,
                    label=p.get("label") or f"Period {idx}",
                    start_time=p.get("startTime") or "08:00",
                    end_time=p.get("endTime") or "08:45",
                    is_break=is_brk,
                    period_number=None if is_brk else num,
                    order=idx,
                )
                periods_count += 1
                if not is_brk:
                    num += 1
        else:
            periods_count = SchoolPeriod.objects.filter(school=school).count()

        st, _ = SchoolSettings.objects.get_or_create(school=school)
        if template.default_grading:
            st.grading_scale = template.default_grading
            st.save(update_fields=["grading_scale"])

        summary = {
            "templateId": str(template.id),
            "templateName": template.name,
            "defaultGrading": template.default_grading,
            "classesCount": classes_count,
            "subjectsCount": subjects_count,
            "periodsCount": periods_count,
            "appliedAt": timezone.now().isoformat(),
        }
        TenantCustomization.objects.update_or_create(
            school=school,
            key="onboarding_template",
            defaults={"config": summary},
        )
        return summary
