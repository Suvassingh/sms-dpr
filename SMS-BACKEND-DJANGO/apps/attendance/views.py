import calendar
from datetime import date, datetime
from django.db import transaction
from django.db.models import F
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from apps.accounts.models import SchoolClass, StudentProfile
from apps.attendance.models import AttendanceEntry, AttendanceRecord, AttendanceSession
from apps.communication.views_notifications import dispatch_templated_notification, get_school_notification_prefs
from core.mail import send_absent_alert_mail
from core.permissions import has_teacher_perm, is_role
from core.responses import fail, ok


def _parse_date(val) -> date:
    if isinstance(val, date):
        return val
    return date.fromisoformat(str(val)[:10])


def _teacher_classes(user):
    return list(user.teacher_profile.assigned_classes.all())


def _serialize_session(session: AttendanceSession) -> dict:
    records = []
    for r in session.records.select_related("student__user").all():
        records.append(
            {
                "_id": str(r.id),
                "student": {
                    "_id": str(r.student.user_id),
                    "id": str(r.student.user_id),
                    "name": r.student.user.name,
                    "studentId": r.student.student_id,
                    "rollNumber": r.student.roll_number,
                    "photo": r.student.user.photo,
                },
                "status": r.status,
                "remark": r.remark,
            }
        )
    marked_by = None
    if session.marked_by:
        tid = getattr(getattr(session.marked_by, "teacher_profile", None), "teacher_id", "")
        marked_by = {
            "_id": str(session.marked_by_id),
            "name": session.marked_by.name,
            "teacherId": tid,
        }
    return {
        "_id": str(session.id),
        "id": str(session.id),
        "school": str(session.school_id),
        "class": session.class_name,
        "section": session.section,
        "date": session.date.isoformat(),
        "markedBy": marked_by,
        "subject": session.subject,
        "records": records,
        "createdAt": session.created_at.isoformat() if session.created_at else None,
    }


def _send_absent_alerts(student_ids, att_date: date, update_streak: bool = False):
    if not student_ids:
        return
    students = StudentProfile.objects.filter(user_id__in=student_ids).select_related("user", "school", "parent__user")
    date_str = att_date.strftime("%Y-%m-%d")
    for sp in students:
        if update_streak:
            sp.streak_days = 0
            sp.save(update_fields=["streak_days"])
        prefs = get_school_notification_prefs(sp.school)
        if not prefs.get("attendanceAlerts", True):
            continue
        ctx = {
            "studentName": sp.user.name,
            "date": date_str,
            "class": sp.class_name,
            "section": sp.section,
        }
        if sp.parent and sp.parent.user:
            dispatch_templated_notification(
                school=sp.school,
                user=sp.parent.user,
                code="absence_alert",
                context=ctx,
                fallback_title=f"Absence Alert — {sp.user.name}",
                fallback_body=f"Your child {sp.user.name} (Class {sp.class_name}-{sp.section}) was marked absent on {date_str}.",
                category="attendance",
                pref_key="attendanceAlerts",
                link="/parent-attendance",
            )
        dispatch_templated_notification(
            school=sp.school,
            user=sp.user,
            code="absence_alert",
            context=ctx,
            fallback_title="Attendance Absence Recorded",
            fallback_body=f"You were marked absent on {date_str}.",
            category="attendance",
            pref_key="attendanceAlerts",
            link="/attendance",
        )


@api_view(["POST"])
@permission_classes([is_role("schooladmin", "teacher"), has_teacher_perm("canMarkAttendance")])
def mark_attendance(request):
    student_class = request.data.get("studentClass") or ""
    section = request.data.get("section") or ""
    raw_date = request.data.get("date")
    records = request.data.get("records") or []
    subject = request.data.get("subject") or ""

    if not raw_date:
        return fail("date is required.", 400)
    att_date = _parse_date(raw_date)

    if request.user.role == "teacher":
        assigned = _teacher_classes(request.user)
        if not assigned:
            return fail("No class assigned to you yet.", 403)
        match = next((c for c in assigned if c.name == student_class and c.section == section.upper()), None)
        if not match:
            student_class = assigned[0].name
            section = assigned[0].section

    with transaction.atomic():
        existing = AttendanceSession.objects.filter(
            school=request.school, class_name=student_class, section=section, date=att_date
        ).first()
        if existing:
            existing.marked_by = request.user
            existing.subject = subject
            existing.save(update_fields=["marked_by", "subject"])
            existing.records.all().delete()
            for r in records:
                sp = StudentProfile.objects.filter(user_id=r["student"], school=request.school).first()
                if sp:
                    AttendanceEntry.objects.create(
                        session=existing,
                        student=sp,
                        status=r.get("status", "present"),
                        remark=r.get("remark", ""),
                    )
            return ok(data=_serialize_session(existing), message="Attendance updated.")

        session = AttendanceSession.objects.create(
            school=request.school,
            class_name=student_class,
            section=section,
            date=att_date,
            marked_by=request.user,
            subject=subject,
        )
        for r in records:
            sp = StudentProfile.objects.filter(user_id=r["student"], school=request.school).first()
            if sp:
                AttendanceEntry.objects.create(
                    session=session,
                    student=sp,
                    status=r.get("status", "present"),
                    remark=r.get("remark", ""),
                )

    absent_ids = [r["student"] for r in records if r.get("status") == "absent"]
    _send_absent_alerts(absent_ids, att_date, update_streak=True)

    present_ids = [r["student"] for r in records if r.get("status") == "present"]
    if present_ids:
        StudentProfile.objects.filter(user_id__in=present_ids).update(
            streak_days=F("streak_days") + 1,
            points=F("points") + 2,
            last_attendance=datetime.combine(att_date, datetime.min.time(), tzinfo=timezone.utc),
        )
        for sp in StudentProfile.objects.filter(user_id__in=present_ids, streak_days__gte=30):
            badges = list(sp.badges or [])
            if "30-Day Streak" not in badges:
                badges.append("30-Day Streak")
                sp.badges = badges
                sp.points += 50
                sp.save(update_fields=["badges", "points"])

    return ok(data=_serialize_session(session), message="Attendance marked.", status_code=201)


@api_view(["GET"])
@permission_classes([is_role("schooladmin", "teacher")])
def get_attendance_by_date(request):
    student_class = request.query_params.get("studentClass")
    section = request.query_params.get("section") or ""
    raw_date = request.query_params.get("date")
    if not raw_date:
        return fail("date is required.", 400)
    att_date = _parse_date(raw_date)

    if request.user.role == "teacher":
        assigned = _teacher_classes(request.user)
        if not assigned:
            return ok(data=None, message="No class assigned")
        match = next((c for c in assigned if c.name == student_class and c.section == section.upper()), None)
        if not match:
            student_class = assigned[0].name
            section = assigned[0].section

    qs = AttendanceSession.objects.filter(school=request.school, date=att_date)
    if student_class:
        qs = qs.filter(class_name=student_class)
    if section:
        qs = qs.filter(section=section)
    session = qs.first()
    return ok(data=_serialize_session(session) if session else None)


@api_view(["GET"])
@permission_classes([is_role("schooladmin", "teacher", "student", "parent")])
def get_student_attendance(request, student_id=None):
    target_id = student_id or str(request.user.id)
    month = request.query_params.get("month")
    year = request.query_params.get("year")

    qs = AttendanceEntry.objects.filter(student__user_id=target_id, session__school=request.school).select_related("session")
    if month and year:
        m, y = int(month), int(year)
        last_day = calendar.monthrange(y, m)[1]
        qs = qs.filter(session__date__gte=date(y, m, 1), session__date__lte=date(y, m, last_day))

    student_records = [
        {
            "date": e.session.date.isoformat(),
            "status": e.status,
            "class": e.session.class_name,
            "section": e.session.section,
            "remark": e.remark,
        }
        for e in qs
    ]
    total = len(student_records)
    present = sum(1 for r in student_records if r["status"] == "present")
    absent = sum(1 for r in student_records if r["status"] == "absent")
    late = sum(1 for r in student_records if r["status"] == "late")
    percentage = round((present / total) * 100) if total > 0 else 0

    return ok(
        data={
            "records": student_records,
            "summary": {"total": total, "present": present, "absent": absent, "late": late, "percentage": percentage},
        }
    )


@api_view(["GET"])
@permission_classes([is_role("schooladmin", "teacher")])
def get_monthly_report(request):
    student_class = request.query_params.get("studentClass")
    section = request.query_params.get("section")
    month = request.query_params.get("month")
    year = request.query_params.get("year")
    if not month or not year:
        return fail("month and year are required.", 400)

    m, y = int(month), int(year)
    last_day = calendar.monthrange(y, m)[1]
    qs = (
        AttendanceRecord.objects.filter(
            school=request.school, date__gte=date(y, m, 1), date__lte=date(y, m, last_day)
        )
        .select_related("student__user", "class_ref")
    )
    if student_class:
        qs = qs.filter(class_ref__name=student_class)
        if section:
            qs = qs.filter(class_ref__section=section.upper())

    grouped = {}
    for r in qs:
        cls_name = r.class_ref.name
        sec_name = r.class_ref.section
        d_str = r.date.isoformat()
        key = f"{cls_name}_{sec_name}_{d_str}"
        if key not in grouped:
            grouped[key] = {"class": cls_name, "section": sec_name, "date": d_str, "records": []}
        grouped[key]["records"].append(
            {
                "student": {
                    "_id": str(r.student.user_id),
                    "id": str(r.student.user_id),
                    "name": r.student.user.name,
                    "studentId": r.student.student_id,
                    "rollNumber": r.student.roll_number,
                },
                "status": r.status,
            }
        )
    return ok(data=list(grouped.values()))


@api_view(["GET"])
@permission_classes([is_role("schooladmin", "teacher")])
def get_today_absentees(request):
    today = timezone.localdate()
    qs = AttendanceSession.objects.filter(school=request.school, date=today)
    if request.user.role == "teacher":
        assigned = _teacher_classes(request.user)
        if not assigned:
            return ok(data=[], count=0, message="No class assigned")
        from django.db.models import Q

        cond = Q()
        for c in assigned:
            cond |= Q(class_name=c.name, section=c.section)
        qs = qs.filter(cond)

    absentees = []
    for s in qs:
        for e in s.records.filter(status="absent").select_related("student__user"):
            absentees.append(
                {
                    "student": {
                        "_id": str(e.student.user_id),
                        "name": e.student.user.name,
                        "studentId": e.student.student_id,
                        "class": e.student.class_name,
                        "section": e.student.section,
                        "photo": e.student.user.photo,
                    },
                    "class": s.class_name,
                    "section": s.section,
                }
            )
    return ok(data=absentees, count=len(absentees))


@api_view(["POST"])
@permission_classes([is_role("schooladmin", "teacher"), has_teacher_perm("canMarkAttendance")])
def bulk_attendance(request):
    class_id = request.data.get("classId")
    raw_date = request.data.get("date")
    attendance_list = request.data.get("attendance")
    if not class_id or not raw_date or not isinstance(attendance_list, list) or not attendance_list:
        return fail("classId, date and attendance[] required.", 400)

    cls = SchoolClass.objects.filter(id=class_id, school=request.school).first()
    if not cls:
        return fail("Class not found.", 404)

    if request.user.role == "teacher":
        if not any(str(c.id) == str(class_id) for c in _teacher_classes(request.user)):
            return fail("Not your assigned class.", 403)

    norm_date = _parse_date(raw_date)
    role_label = "admin" if request.user.role == "schooladmin" else "teacher"

    with transaction.atomic():
        for item in attendance_list:
            sp = StudentProfile.objects.filter(user_id=item["studentId"], school=request.school).first()
            if not sp:
                continue
            AttendanceRecord.objects.update_or_create(
                school=request.school,
                student=sp,
                date=norm_date,
                defaults={
                    "class_ref": cls,
                    "status": item["status"],
                    "marked_by_id": request.user.id,
                    "marked_by_role": role_label,
                    "marked_by_name": request.user.name or "",
                },
            )

    absent_ids = [r["studentId"] for r in attendance_list if r.get("status") == "absent"]
    _send_absent_alerts(absent_ids, norm_date)
    return ok(message=f"Attendance saved for {len(attendance_list)} students.")


@api_view(["POST"])
@permission_classes([is_role("schooladmin", "teacher"), has_teacher_perm("canMarkAttendance")])
def single_attendance(request):
    student_id = request.data.get("studentId")
    class_id = request.data.get("classId")
    raw_date = request.data.get("date")
    status_val = request.data.get("status")
    if not student_id or not class_id or not raw_date or not status_val:
        return fail("studentId, classId, date, status required.", 400)
    if status_val not in ("present", "absent", "late"):
        return fail("Invalid status.", 400)

    cls = SchoolClass.objects.filter(id=class_id, school=request.school).first()
    if not cls:
        return fail("Class not found.", 404)
    if request.user.role == "teacher":
        if not any(str(c.id) == str(class_id) for c in _teacher_classes(request.user)):
            return fail("Not your assigned class.", 403)

    sp = StudentProfile.objects.filter(user_id=student_id, school=request.school).first()
    if not sp:
        return fail("Student not found.", 404)

    norm_date = _parse_date(raw_date)
    role_label = "admin" if request.user.role == "schooladmin" else "teacher"
    rec, _ = AttendanceRecord.objects.update_or_create(
        school=request.school,
        student=sp,
        date=norm_date,
        defaults={
            "class_ref": cls,
            "status": status_val,
            "marked_by_id": request.user.id,
            "marked_by_role": role_label,
            "marked_by_name": request.user.name or "",
        },
    )
    return ok(
        data={
            "_id": str(rec.id),
            "studentId": str(sp.user_id),
            "classId": str(cls.id),
            "date": rec.date.isoformat(),
            "status": rec.status,
            "markedBy": {"id": str(rec.marked_by_id), "role": rec.marked_by_role, "name": rec.marked_by_name},
        },
        message="Attendance saved.",
    )


@api_view(["GET"])
@permission_classes([is_role("schooladmin", "teacher", "student", "parent")])
def get_student_history(request, student_id):
    if request.user.role == "student" and str(request.user.id) != str(student_id):
        return fail("Access denied.", 403)
    if request.user.role == "parent":
        child_ids = [str(uid) for uid in request.user.parent_profile.students.values_list("user_id", flat=True)]
        if str(student_id) not in child_ids:
            return fail("Access denied.", 403)

    qs = (
        AttendanceRecord.objects.filter(school=request.school, student__user_id=student_id)
        .select_related("class_ref")
        .order_by("-date")
    )
    month = request.query_params.get("month")
    year = request.query_params.get("year")
    if month and year:
        m, y = int(month), int(year)
        last_day = calendar.monthrange(y, m)[1]
        qs = qs.filter(date__gte=date(y, m, 1), date__lte=date(y, m, last_day))

    records = list(qs)
    total = len(records)
    present = sum(1 for r in records if r.status == "present")
    absent = sum(1 for r in records if r.status == "absent")
    late = sum(1 for r in records if r.status == "late")
    percentage = round(((present + late) / total) * 100) if total > 0 else 0

    return ok(
        data={
            "records": [
                {
                    "_id": str(r.id),
                    "date": r.date.isoformat(),
                    "status": r.status,
                    "markedBy": {"id": str(r.marked_by_id), "role": r.marked_by_role, "name": r.marked_by_name},
                    "class": f"{r.class_ref.name}-{r.class_ref.section}" if r.class_ref else "",
                }
                for r in records
            ],
            "summary": {"total": total, "present": present, "absent": absent, "late": late, "percentage": percentage},
        }
    )


@api_view(["GET"])
@permission_classes([is_role("schooladmin", "teacher")])
def get_class_attendance(request, class_id):
    cls = SchoolClass.objects.filter(id=class_id, school=request.school).first()
    if not cls:
        return fail("Class not found.", 404)
    if request.user.role == "teacher":
        if not any(str(c.id) == str(class_id) for c in _teacher_classes(request.user)):
            return fail("Not your assigned class.", 403)

    students = (
        StudentProfile.objects.filter(
            school=request.school, class_name=cls.name, section=cls.section, user__is_active=True
        )
        .select_related("user")
        .order_by("roll_number")
    )
    raw_date = request.query_params.get("date")
    rec_map = {}
    if raw_date:
        norm_date = _parse_date(raw_date)
        for r in AttendanceRecord.objects.filter(school=request.school, class_ref=cls, date=norm_date):
            rec_map[str(r.student_id)] = r.status

    data = [
        {
            "student": {
                "_id": str(s.user_id),
                "id": str(s.user_id),
                "name": s.user.name,
                "photo": s.user.photo,
                "rollNumber": s.roll_number,
            },
            "status": rec_map.get(str(s.id)),
        }
        for s in students
    ]
    return ok(data=data)
