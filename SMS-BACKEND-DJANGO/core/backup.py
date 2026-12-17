from datetime import date
from django.db import transaction
from django.utils import timezone
from apps.accounts.models import (
    AcademicSession,
    School,
    SchoolClass,
    SchoolSettings,
    StudentCategory,
    StudentProfile,
    TeacherProfile,
)
from apps.academics.models import Subject
from apps.fees.models import Concession, Expense, FeePayment, FeeStructure, IncomeRecord
from apps.hr.models import Department, Designation, StaffProfile
from apps.library.models import Book, BookCategory


def build_tenant_backup_dict(school: School) -> dict:
    st = SchoolSettings.objects.filter(school=school).first()
    return {
        "schemaVersion": "2.0",
        "exportedAt": timezone.now().isoformat(),
        "school": {
            "id": str(school.id),
            "schoolName": school.school_name,
            "schoolCode": school.school_code,
            "schoolEmail": school.school_email,
            "schoolPhone": school.school_phone,
            "schoolAddress": school.school_address,
            "website": school.website,
            "primaryColor": school.primary_color,
            "secondaryColor": school.secondary_color,
            "status": school.status,
        },
        "settings": (
            {
                "timezone": st.timezone,
                "dateFormat": st.date_format,
                "currencySymbol": st.currency_symbol,
                "language": st.language,
                "gradingScale": st.grading_scale,
                "termStructure": st.term_structure,
                "attendanceLockDays": st.attendance_lock_days,
                "enabledModules": st.enabled_modules,
                "notificationPrefs": st.notification_prefs,
            }
            if st
            else None
        ),
        "sessions": [
            {
                "name": s.name,
                "startDate": s.start_date.isoformat(),
                "endDate": s.end_date.isoformat(),
                "isCurrent": s.is_current,
            }
            for s in AcademicSession.objects.filter(school=school)
        ],
        "studentCategories": [
            {"name": c.name, "description": c.description}
            for c in StudentCategory.objects.filter(school=school)
        ],
        "classes": [
            {"name": c.name, "section": c.section, "room": c.room, "subjects": c.subjects}
            for c in SchoolClass.objects.filter(school=school)
        ],
        "subjects": [
            {"name": sb.name, "code": sb.code, "description": sb.description}
            for sb in Subject.objects.filter(school=school)
        ],
        "departments": [
            {"name": d.name, "code": d.code, "description": d.description}
            for d in Department.objects.filter(school=school)
        ],
        "bookCategories": [
            {"name": bc.name, "description": bc.description}
            for bc in BookCategory.objects.filter(school=school)
        ],
        "books": [
            {
                "title": b.title,
                "author": b.author,
                "isbn": b.isbn,
                "category": b.category,
                "publisher": b.publisher,
                "totalCopies": b.total_copies,
                "availableCopies": b.available_copies,
                "shelfNumber": b.shelf_number,
                "publishYear": b.publish_year,
            }
            for b in Book.objects.filter(school=school)
        ],
        "counts": {
            "students": StudentProfile.objects.filter(school=school).count(),
            "teachers": TeacherProfile.objects.filter(school=school).count(),
            "staff": StaffProfile.objects.filter(school=school).count(),
            "feeStructures": FeeStructure.objects.filter(school=school).count(),
            "feePayments": FeePayment.objects.filter(school=school).count(),
            "concessions": Concession.objects.filter(school=school).count(),
            "expenses": Expense.objects.filter(school=school).count(),
            "income": IncomeRecord.objects.filter(school=school).count(),
        },
    }


def restore_tenant_from_dict(payload: dict, target_school: School | None = None) -> dict:
    if not isinstance(payload, dict) or "school" not in payload:
        raise ValueError("Invalid tenant backup payload.")

    s_info = payload["school"] or {}
    restored = {
        "sessions": 0,
        "studentCategories": 0,
        "classes": 0,
        "subjects": 0,
        "departments": 0,
        "bookCategories": 0,
        "books": 0,
    }

    with transaction.atomic():
        school = target_school
        if school is None:
            code = s_info.get("schoolCode") or "RESTORED-001"
            school, _ = School.objects.get_or_create(
                school_code=code,
                defaults={
                    "school_name": s_info.get("schoolName") or "Restored School",
                    "school_email": s_info.get("schoolEmail") or "",
                    "school_phone": s_info.get("schoolPhone") or "",
                    "school_address": s_info.get("schoolAddress") or "",
                    "is_verified": True,
                },
            )

        for field_key, attr in [
            ("schoolName", "school_name"),
            ("schoolEmail", "school_email"),
            ("schoolPhone", "school_phone"),
            ("schoolAddress", "school_address"),
            ("website", "website"),
            ("primaryColor", "primary_color"),
            ("secondaryColor", "secondary_color"),
        ]:
            if s_info.get(field_key):
                setattr(school, attr, s_info[field_key])
        school.save()

        st_data = payload.get("settings")
        if isinstance(st_data, dict):
            st, _ = SchoolSettings.objects.get_or_create(school=school)
            for k, attr in [
                ("timezone", "timezone"),
                ("dateFormat", "date_format"),
                ("currencySymbol", "currency_symbol"),
                ("language", "language"),
                ("gradingScale", "grading_scale"),
                ("termStructure", "term_structure"),
                ("attendanceLockDays", "attendance_lock_days"),
                ("enabledModules", "enabled_modules"),
                ("notificationPrefs", "notification_prefs"),
            ]:
                if k in st_data and st_data[k] is not None:
                    setattr(st, attr, st_data[k])
            st.save()

        for ses in payload.get("sessions") or []:
            if ses.get("name") and ses.get("startDate") and ses.get("endDate"):
                AcademicSession.objects.update_or_create(
                    school=school,
                    name=ses["name"],
                    defaults={
                        "start_date": date.fromisoformat(ses["startDate"][:10]),
                        "end_date": date.fromisoformat(ses["endDate"][:10]),
                        "is_current": bool(ses.get("isCurrent", False)),
                    },
                )
                restored["sessions"] += 1

        for cat in payload.get("studentCategories") or []:
            if cat.get("name"):
                StudentCategory.objects.update_or_create(
                    school=school,
                    name=cat["name"],
                    defaults={"description": cat.get("description") or ""},
                )
                restored["studentCategories"] += 1

        for cls in payload.get("classes") or []:
            if cls.get("name"):
                SchoolClass.objects.update_or_create(
                    school=school,
                    name=cls["name"],
                    section=(cls.get("section") or "A").upper(),
                    defaults={"room": cls.get("room") or "", "subjects": cls.get("subjects") or []},
                )
                restored["classes"] += 1

        for sb in payload.get("subjects") or []:
            if sb.get("name") and sb.get("code"):
                Subject.objects.update_or_create(
                    school=school,
                    code=sb["code"].upper(),
                    defaults={"name": sb["name"], "description": sb.get("description") or ""},
                )
                restored["subjects"] += 1

        for dp in payload.get("departments") or []:
            if dp.get("name"):
                Department.objects.update_or_create(
                    school=school,
                    name=dp["name"],
                    defaults={"code": dp.get("code") or "", "description": dp.get("description") or ""},
                )
                restored["departments"] += 1

        for bc in payload.get("bookCategories") or []:
            if bc.get("name"):
                BookCategory.objects.update_or_create(
                    school=school,
                    name=bc["name"],
                    defaults={"description": bc.get("description") or ""},
                )
                restored["bookCategories"] += 1

        for bk in payload.get("books") or []:
            if bk.get("title") and bk.get("author"):
                Book.objects.get_or_create(
                    school=school,
                    title=bk["title"],
                    author=bk["author"],
                    defaults={
                        "isbn": bk.get("isbn") or "",
                        "category": bk.get("category") or "",
                        "publisher": bk.get("publisher") or "",
                        "total_copies": int(bk.get("totalCopies") or 1),
                        "available_copies": int(bk.get("availableCopies") or 1),
                        "shelf_number": bk.get("shelfNumber") or "",
                        "publish_year": bk.get("publishYear"),
                    },
                )
                restored["books"] += 1

    return {"schoolCode": school.school_code, "restored": restored}
