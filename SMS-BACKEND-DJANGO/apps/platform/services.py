from django.db import transaction
from apps.academics.models import SchoolPeriod, Subject
from apps.accounts.models import SchoolClass, SchoolSettings


def provision_school_from_template(school, template):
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

        for subj in template.default_subjects or []:
            name = (subj.get("name") or "").strip()
            code = (subj.get("code") or name[:4]).strip().upper()
            if name and code:
                Subject.objects.get_or_create(
                    school=school,
                    code=code,
                    defaults={"name": name, "description": subj.get("description", "")},
                )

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
                if not is_brk:
                    num += 1

        st, _ = SchoolSettings.objects.get_or_create(school=school)
        if template.default_grading:
            st.grading_scale = template.default_grading
            st.save(update_fields=["grading_scale"])
