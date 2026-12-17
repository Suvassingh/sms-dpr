import calendar
from datetime import date, datetime, timedelta, timezone as dt_tz
from django.db.models import Avg, Count, Q, Sum
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from apps.accounts.models import StudentProfile, TeacherProfile
from apps.accounts.serializers import serialize_school_summary
from apps.attendance.models import AttendanceEntry, AttendanceRecord
from apps.communication.models import Event, Notice
from apps.communication.views import _serialize_event, _serialize_notice
from apps.exams.models import Exam, Result
from apps.exams.serializers import serialize_exam, serialize_result
from apps.fees.models import FeePayment, FeeStructure
from apps.fees.views import _serialize_payment
from apps.homework.models import Homework
from apps.homework.views import _serialize_homework
from core.permissions import is_role
from core.responses import fail, ok

MONTHS_SHORT = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def _shift_months(d: date, delta_months: int) -> tuple[int, int]:
    idx = (d.year * 12 + (d.month - 1)) + delta_months
    return idx // 12, (idx % 12) + 1


@api_view(["GET"])
@permission_classes([is_role("schooladmin")])
def admin_dashboard(request):
    school = request.school
    today = timezone.localdate()
    now = timezone.now()

    total_teachers = TeacherProfile.objects.filter(school=school, user__is_active=True).count()
    total_students = StudentProfile.objects.filter(school=school, user__is_active=True).count()
    fee_agg = FeePayment.objects.filter(school=school, status="paid").aggregate(t=Sum("paid_amount"))["t"] or 0
    fee_total = float(fee_agg)

    recent_notices = list(
        Notice.objects.filter(school=school).select_related("posted_by").order_by("-created_at")[:5]
    )
    upcoming_exams = list(
        Exam.objects.filter(school=school, date__gte=today, status="upcoming")
        .select_related("created_by__teacher_profile")
        .order_by("date")[:5]
    )

    today_recs = list(AttendanceRecord.objects.filter(school=school, date=today))
    today_present = sum(1 for r in today_recs if r.status in ("present", "late"))
    today_absent = sum(1 for r in today_recs if r.status == "absent")

    # Last 7 days attendance overview
    week_start = today - timedelta(days=6)
    week_recs = list(AttendanceRecord.objects.filter(school=school, date__gte=week_start, date__lte=today))
    attendance_overview = []
    for i in range(6, -1, -1):
        d = today - timedelta(days=i)
        day_recs = [r for r in week_recs if r.date == d]
        attendance_overview.append(
            {
                "day": d.strftime("%a"),
                "present": sum(1 for r in day_recs if r.status in ("present", "late")),
                "absent": sum(1 for r in day_recs if r.status == "absent"),
            }
        )

    # Last 6 months fee chart
    fee_monthly = []
    for m_offset in range(-5, 1):
        y, m = _shift_months(today, m_offset)
        last_day = calendar.monthrange(y, m)[1]
        m_start = datetime(y, m, 1, tzinfo=dt_tz.utc)
        m_end = datetime(y, m, last_day, 23, 59, 59, tzinfo=dt_tz.utc)
        coll = (
            FeePayment.objects.filter(school=school, status="paid", paid_date__gte=m_start, paid_date__lte=m_end).aggregate(
                t=Sum("paid_amount")
            )["t"]
            or 0
        )
        pend = (
            FeePayment.objects.filter(
                school=school,
                status__in=["pending", "partial", "overdue"],
                created_at__gte=m_start,
                created_at__lte=m_end,
            ).aggregate(t=Sum("amount"))["t"]
            or 0
        )
        fee_monthly.append(
            {"month": MONTHS_SHORT[m - 1], "collected": float(coll), "pending": float(pend)}
        )

    # Top 5 classes performance
    class_counts = (
        StudentProfile.objects.filter(school=school, user__is_active=True)
        .exclude(class_name="")
        .values("class_name")
        .annotate(cnt=Count("id"))
        .order_by("-cnt")[:5]
    )
    class_performance = []
    for row in class_counts:
        cname = row["class_name"]
        avg_val = (
            Result.objects.filter(school=school, student__class_name=cname, student__user__is_active=True).aggregate(
                a=Avg("percentage")
            )["a"]
            or 0
        )
        class_performance.append({"name": f"Class {cname}", "avg": round(avg_val)})

    # Pending fees (actual + virtual)
    actual_fees = list(
        FeePayment.objects.filter(school=school, status__in=["pending", "partial", "overdue"])
        .select_related("student__user")
        .order_by("-due_date")[:10]
    )
    actual_pending = [
        {
            "name": f.student.user.name if f.student else "Unknown",
            "class": f"{f.student.class_name}{'-' + f.student.section if f.student.section else ''}" if f.student else "—",
            "amount": float(f.amount),
            "paid": float(f.paid_amount),
            "photo": f.student.user.photo if f.student else "",
            "title": f.title or "Fee",
            "dueDate": f.due_date.isoformat() if f.due_date else None,
            "status": f.status,
        }
        for f in actual_fees
    ]

    structures = list(FeeStructure.objects.filter(school=school, is_active=True))
    virtual_pending = []
    for fs in structures:
        students_in_cls = StudentProfile.objects.filter(
            school=school, class_name=fs.class_name, user__is_active=True
        ).select_related("user")
        paid_ids = set(
            FeePayment.objects.filter(school=school, fee_structure=fs).values_list("student_id", flat=True)
        )
        for stu in students_in_cls:
            if stu.id not in paid_ids:
                virtual_pending.append(
                    {
                        "name": stu.user.name,
                        "class": f"{stu.class_name}{'-' + stu.section if stu.section else ''}",
                        "amount": float(fs.amount),
                        "paid": 0,
                        "photo": stu.user.photo,
                        "title": fs.title,
                        "dueDate": fs.due_date.isoformat() if fs.due_date else None,
                        "status": "overdue" if fs.due_date and fs.due_date < today else "pending",
                    }
                )

    seen = set()
    pending_fee_students = []
    for item in actual_pending + virtual_pending:
        key = f"{item['name']}|{item['title']}"
        if key not in seen:
            seen.add(key)
            pending_fee_students.append(item)
        if len(pending_fee_students) >= 10:
            break

    calendar_events = [
        {
            "_id": str(ev.id),
            "title": ev.title,
            "startDate": ev.start_date.isoformat(),
            "eventType": ev.event_type,
        }
        for ev in Event.objects.filter(
            school=school, start_date__gte=now, start_date__lte=now + timedelta(days=60)
        ).order_by("start_date")[:20]
    ]

    recent_payments = list(
        FeePayment.objects.filter(school=school, status="paid")
        .select_related("student__user")
        .order_by("-paid_date")[:3]
    )
    recent_enrollments = list(
        StudentProfile.objects.filter(school=school, user__is_active=True)
        .select_related("user")
        .order_by("-created_at")[:3]
    )

    activities = []
    for f in recent_payments:
        dt = f.paid_date or f.created_at
        activities.append(
            {
                "type": "fee",
                "text": f"Fee payment received — {f.student.user.name if f.student else 'Student'} (₹{float(f.paid_amount):g})",
                "time": dt.isoformat() if dt else None,
                "_ts": dt.timestamp() if dt else 0,
            }
        )
    for s in recent_enrollments:
        dt = s.created_at
        activities.append(
            {
                "type": "student",
                "text": f"Student enrolled — {s.user.name} (Class {s.class_name})",
                "time": dt.isoformat() if dt else None,
                "_ts": dt.timestamp() if dt else 0,
            }
        )
    for n in recent_notices[:2]:
        dt = n.created_at
        activities.append(
            {
                "type": "notice",
                "text": f"Notice posted — {n.title}",
                "time": dt.isoformat() if dt else None,
                "_ts": dt.timestamp() if dt else 0,
            }
        )
    activities.sort(key=lambda x: x["_ts"], reverse=True)
    recent_activity = [{k: v for k, v in a.items() if k != "_ts"} for a in activities[:5]]

    return ok(
        data={
            "stats": {
                "totalTeachers": total_teachers,
                "totalStudents": total_students,
                "feeCollected": fee_total,
                "todayPresent": today_present,
                "todayAbsent": today_absent,
            },
            "attendanceOverview": attendance_overview,
            "feeMonthly": fee_monthly,
            "classPerformance": class_performance,
            "upcomingExams": [serialize_exam(e) for e in upcoming_exams],
            "pendingFeeStudents": pending_fee_students,
            "calendarEvents": calendar_events,
            "recentActivity": recent_activity,
        }
    )


@api_view(["GET"])
@permission_classes([is_role("teacher")])
def teacher_dashboard(request):
    school = request.school
    teacher = TeacherProfile.objects.select_related("user").prefetch_related("assigned_classes").get(user=request.user)
    assigned_classes = list(teacher.assigned_classes.all())
    class_count = len(assigned_classes)
    today = timezone.localdate()
    now = timezone.now()

    if assigned_classes:
        cond = Q()
        for c in assigned_classes:
            cond |= Q(class_name=c.name, section__iexact=c.section)
        my_student_count = StudentProfile.objects.filter(school=school, user__is_active=True).filter(cond).count()
        class_ids = [c.id for c in assigned_classes]
        today_recs = list(AttendanceRecord.objects.filter(school=school, class_ref_id__in=class_ids, date=today))
    else:
        my_student_count = 0
        class_ids = []
        today_recs = []

    today_total = len(today_recs)
    today_present = sum(1 for r in today_recs if r.status in ("present", "late"))
    today_attendance_pct = round((today_present / today_total) * 100) if today_total > 0 else None

    pending_homework = Homework.objects.filter(
        school=school, assigned_by=request.user, is_active=True, due_date__gte=now
    ).count()

    recent_hw_docs = list(
        Homework.objects.filter(school=school, assigned_by=request.user, is_active=True)
        .prefetch_related("submissions")
        .order_by("-created_at")[:5]
    )
    recent_homework = []
    for hw in recent_hw_docs:
        stu_qs = StudentProfile.objects.filter(school=school, user__is_active=True, class_name=hw.class_name)
        if hw.section:
            stu_qs = stu_qs.filter(section__iexact=hw.section)
        recent_homework.append(
            {
                "_id": str(hw.id),
                "title": hw.title,
                "class": f"{hw.class_name}{'-' + hw.section if hw.section else ''}",
                "due": hw.due_date.isoformat(),
                "submissions": hw.submissions.count(),
                "total": stu_qs.count(),
                "subject": hw.subject,
            }
        )

    month_start = date(today.year, today.month, 1)
    last_day = calendar.monthrange(today.year, today.month)[1]
    month_name = MONTHS_SHORT[today.month - 1]
    weekly_trend = []
    cursor = month_start
    week_idx = 1
    while week_idx <= 6 and cursor <= today:
        w_start = cursor
        w_end = min(cursor + timedelta(days=6), date(today.year, today.month, last_day))
        atts = (
            list(
                AttendanceRecord.objects.filter(
                    school=school, class_ref_id__in=class_ids, date__gte=w_start, date__lte=w_end
                )
            )
            if class_ids
            else []
        )
        wt = len(atts)
        wp = sum(1 for r in atts if r.status in ("present", "late"))
        weekly_trend.append(
            {
                "week": f"W{week_idx}",
                "label": f"{month_name} {w_start.day}-{w_end.day}",
                "rate": round((wp / wt) * 100) if wt > 0 else 0,
            }
        )
        cursor = cursor + timedelta(days=7)
        week_idx += 1

    class_performance = []
    for cls in assigned_classes:
        label = f"{cls.name}{'-' + cls.section if cls.section else ''}"
        avg_val = (
            Result.objects.filter(
                school=school,
                student__class_name=cls.name,
                student__section__iexact=cls.section,
                student__user__is_active=True,
            ).aggregate(a=Avg("percentage"))["a"]
            or 0
        )
        class_performance.append({"name": label, "avg": round(avg_val)})

    return ok(
        data={
            "teacher": {
                "name": teacher.user.name,
                "teacherId": teacher.teacher_id,
                "classCount": class_count,
                "subjects": teacher.subjects or [],
            },
            "stats": {
                "classCount": class_count,
                "myStudentCount": my_student_count,
                "todayAttendancePct": today_attendance_pct,
                "pendingHomework": pending_homework,
            },
            "weeklyTrendMonth": f"{month_name} {today.year}",
            "weeklyTrend": weekly_trend,
            "classPerformance": class_performance,
            "recentHomework": recent_homework,
        }
    )


@api_view(["GET"])
@permission_classes([is_role("student")])
def student_dashboard(request):
    sp = StudentProfile.objects.select_related("user", "school", "class_teacher__user").get(user=request.user)
    today = timezone.localdate()
    now = timezone.now()

    recent_results = list(
        Result.objects.filter(student=sp)
        .select_related("exam", "test__subject", "scheduled_exam", "exam_subject__subject")
        .order_by("-created_at")[:5]
    )
    hw_qs = (
        Homework.objects.filter(school=request.school, class_name=sp.class_name, is_active=True, due_date__gte=now)
        .exclude(submissions__student=sp)
        .select_related("assigned_by__teacher_profile")
        .prefetch_related("submissions__student")
    )
    pending_hw = list(hw_qs)

    all_notices = list(
        Notice.objects.filter(school=request.school).select_related("posted_by").order_by("-created_at")[:20]
    )
    notices = [
        n
        for n in all_notices
        if "all" in (n.target_roles or [])
        or "student" in (n.target_roles or [])
        or (sp.class_name and n.target_class == sp.class_name)
    ][:5]

    upcoming_exams = list(
        Exam.objects.filter(school=request.school, class_name=sp.class_name, date__gte=today, status="upcoming")
        .select_related("created_by__teacher_profile")
        .order_by("date")[:3]
    )
    upcoming_events = list(
        Event.objects.filter(school=request.school, start_date__gte=now).order_by("start_date")[:3]
    )

    month_start = date(today.year, today.month, 1)
    # Check AttendanceRecord first, fallback to AttendanceEntry
    att_recs = list(AttendanceRecord.objects.filter(school=request.school, student=sp, date__gte=month_start))
    if att_recs:
        total = len(att_recs)
        present = sum(1 for r in att_recs if r.status in ("present", "late"))
    else:
        entries = list(
            AttendanceEntry.objects.filter(
                session__school=request.school, student=sp, session__date__gte=month_start
            )
        )
        total = len(entries)
        present = sum(1 for e in entries if e.status == "present")
    attendance_pct = round((present / total) * 100) if total > 0 else 0
    avg_marks = round(sum(r.percentage for r in recent_results) / len(recent_results)) if recent_results else 0

    ct = None
    if sp.class_teacher:
        ct = {
            "_id": str(sp.class_teacher.user_id),
            "name": sp.class_teacher.user.name,
            "teacherId": sp.class_teacher.teacher_id,
            "phone": sp.class_teacher.user.phone,
        }

    return ok(
        data={
            "student": {
                "name": sp.user.name,
                "studentId": sp.student_id,
                "class": sp.class_name,
                "section": sp.section,
                "points": sp.points,
                "streakDays": sp.streak_days,
                "badges": sp.badges or [],
                "school": serialize_school_summary(sp.school),
                "classTeacher": ct,
            },
            "stats": {
                "attendanceThisMonth": attendance_pct,
                "pendingHomework": len(pending_hw),
                "avgMarks": avg_marks,
            },
            "recentResults": [serialize_result(r) for r in recent_results],
            "pendingHomework": [_serialize_homework(h) for h in pending_hw[:3]],
            "notices": [_serialize_notice(n) for n in notices],
            "upcomingExams": [serialize_exam(e) for e in upcoming_exams],
            "upcomingEvents": [_serialize_event(ev) for ev in upcoming_events],
        }
    )


@api_view(["GET"])
@permission_classes([is_role("parent")])
def parent_dashboard(request):
    pp = request.user.parent_profile
    children = list(pp.students.select_related("user", "school").all())
    today = timezone.localdate()
    now = timezone.now()
    month_start = date(today.year, today.month, 1)

    children_data = []
    for stu in children:
        school = stu.school
        month_att = list(AttendanceRecord.objects.filter(school=school, student=stu, date__gte=month_start))
        total_att = len(month_att)
        present_att = sum(1 for a in month_att if a.status == "present")
        att_pct = round((present_att / total_att) * 100) if total_att > 0 else 0

        raw_payments = list(
            FeePayment.objects.filter(student=stu)
            .select_related("student__user", "fee_structure", "collected_by__user")
            .order_by("-created_at")
        )
        fee_structures = list(FeeStructure.objects.filter(school=school, class_name=stu.class_name, is_active=True))
        linked_ids = {str(p.fee_structure_id) for p in raw_payments if p.fee_structure_id}
        virtual_fees = [
            {
                "_id": str(fs.id),
                "student": str(stu.user_id),
                "feeStructure": str(fs.id),
                "title": fs.title,
                "amount": float(fs.amount),
                "paidAmount": 0,
                "dueDate": fs.due_date.isoformat(),
                "status": "overdue" if fs.due_date < today else "pending",
                "paymentMode": "cash",
                "receiptNo": None,
                "isVirtual": True,
            }
            for fs in fee_structures
            if str(fs.id) not in linked_ids
        ]
        fee_payments = [_serialize_payment(p) for p in raw_payments] + virtual_fees
        total_pending = sum(f["amount"] - (f["paidAmount"] or 0) for f in fee_payments if f["status"] != "paid")
        total_paid = sum(f["paidAmount"] or 0 for f in fee_payments if f["status"] == "paid")

        raw_results = list(
            Result.objects.filter(student=stu, school=school)
            .select_related("exam", "test__subject", "scheduled_exam", "exam_subject__subject")
            .order_by("-created_at")[:5]
        )
        recent_results = []
        for r in raw_results:
            obj = serialize_result(r)
            if not obj["exam"]:
                if r.source_type == "test" and r.test:
                    obj["exam"] = {
                        "subject": r.test.subject.name,
                        "title": r.test.title,
                        "date": r.test.date.isoformat(),
                        "examType": "test",
                    }
                elif r.source_type == "scheduledExam" and r.scheduled_exam:
                    obj["exam"] = {
                        "subject": r.exam_subject.subject.name if r.exam_subject else "Exam",
                        "title": r.scheduled_exam.title,
                        "date": r.scheduled_exam.start_date.isoformat(),
                        "examType": r.scheduled_exam.exam_type,
                    }
            recent_results.append(obj)

        avg_marks = round(sum(r["percentage"] for r in recent_results) / len(recent_results)) if recent_results else 0

        upcoming_exams = [
            serialize_exam(e)
            for e in Exam.objects.filter(school=school, class_name=stu.class_name, date__gte=today, status="upcoming")
            .select_related("created_by__teacher_profile")
            .order_by("date")[:5]
        ]
        all_notices = list(Notice.objects.filter(school=school).select_related("posted_by").order_by("-created_at")[:20])
        notices = [
            _serialize_notice(n)
            for n in all_notices
            if any(role in (n.target_roles or []) for role in ("all", "parent", "student"))
            or (stu.class_name and n.target_class == stu.class_name)
        ][:5]
        pending_hw = [
            _serialize_homework(h)
            for h in Homework.objects.filter(school=school, class_name=stu.class_name, is_active=True, due_date__gte=now)
            .select_related("assigned_by__teacher_profile")
            .prefetch_related("submissions__student")
            .order_by("due_date")[:5]
        ]
        upcoming_events = [
            _serialize_event(ev)
            for ev in Event.objects.filter(school=school, start_date__gte=now).order_by("start_date")[:3]
        ]

        children_data.append(
            {
                "student": {
                    "_id": str(stu.user_id),
                    "name": stu.user.name,
                    "studentId": stu.student_id,
                    "class": stu.class_name,
                    "section": stu.section,
                    "photo": stu.user.photo,
                    "points": stu.points,
                    "streakDays": stu.streak_days,
                },
                "stats": {
                    "attendanceThisMonth": att_pct,
                    "attendancePresent": present_att,
                    "attendanceTotal": total_att,
                    "avgMarks": avg_marks,
                    "totalPending": total_pending,
                    "totalPaid": total_paid,
                },
                "feePayments": fee_payments[:8],
                "recentResults": recent_results,
                "upcomingExams": upcoming_exams,
                "notices": notices,
                "pendingHomework": pending_hw,
                "upcomingEvents": upcoming_events,
            }
        )

    return ok(
        data={
            "parent": {
                "name": request.user.name,
                "email": request.user.email,
                "phone": request.user.phone,
                "relation": pp.relation,
            },
            "children": children_data,
        }
    )


# ── DOCUMENTS (TC, ID CARD, BONAFIDE) ────────────────────────────────────
@api_view(["GET"])
@permission_classes([is_role("schooladmin", "teacher")])
def generate_tc(request, student_id):
    stu = (
        StudentProfile.objects.select_related("user", "school", "class_teacher__user")
        .filter(user_id=student_id, school=request.school)
        .first()
    )
    if not stu:
        return fail("Student not found.", 404)
    school = stu.school
    return ok(
        message="TC data generated.",
        data={
            "type": "Transfer Certificate",
            "studentName": stu.user.name,
            "studentId": stu.student_id,
            "class": stu.class_name,
            "section": stu.section,
            "dateOfBirth": stu.date_of_birth.isoformat() if stu.date_of_birth else None,
            "gender": stu.gender,
            "bloodGroup": stu.blood_group,
            "school": {
                "_id": str(school.id),
                "schoolName": school.school_name,
                "schoolCode": school.school_code,
                "schoolAddress": school.school_address,
            },
            "classTeacher": stu.class_teacher.user.name if stu.class_teacher else "N/A",
            "issuedDate": timezone.localdate().strftime("%d/%m/%Y"),
            "issuedBy": request.user.name,
        },
    )


@api_view(["GET"])
@permission_classes([is_role("schooladmin", "teacher")])
def generate_id_card(request, student_id):
    stu = (
        StudentProfile.objects.select_related("user", "school")
        .filter(user_id=student_id, school=request.school)
        .first()
    )
    if not stu:
        return fail("Student not found.", 404)
    school = stu.school
    year = timezone.localdate().year
    return ok(
        data={
            "type": "ID Card",
            "studentName": stu.user.name,
            "studentId": stu.student_id,
            "class": stu.class_name,
            "section": stu.section,
            "photo": stu.user.photo,
            "bloodGroup": stu.blood_group,
            "phone": stu.user.phone,
            "school": {
                "_id": str(school.id),
                "schoolName": school.school_name,
                "schoolCode": school.school_code,
                "schoolAddress": school.school_address,
                "schoolPhone": school.school_phone,
                "website": school.website,
                "logo": school.logo,
            },
            "academicYear": f"{year}-{year + 1}",
        }
    )


@api_view(["GET"])
@permission_classes([is_role("schooladmin", "teacher")])
def generate_bonafide(request, student_id):
    stu = (
        StudentProfile.objects.select_related("user", "school")
        .filter(user_id=student_id, school=request.school)
        .first()
    )
    if not stu:
        return fail("Student not found.", 404)
    school = stu.school
    return ok(
        data={
            "type": "Bonafide Certificate",
            "studentName": stu.user.name,
            "studentId": stu.student_id,
            "class": stu.class_name,
            "section": stu.section,
            "school": {
                "_id": str(school.id),
                "schoolName": school.school_name,
                "schoolCode": school.school_code,
                "schoolAddress": school.school_address,
            },
            "issuedDate": timezone.localdate().strftime("%d/%m/%Y"),
            "issuedBy": request.user.name,
        }
    )


# ── STUDENT PROGRESS ─────────────────────────────────────────────────────
def _calc_grade(pct: int) -> str:
    if pct >= 90:
        return "A+"
    if pct >= 80:
        return "A"
    if pct >= 70:
        return "B+"
    if pct >= 60:
        return "B"
    if pct >= 50:
        return "C"
    return "F"


def _ordinal(n: int) -> str:
    if 11 <= (n % 100) <= 13:
        return "th"
    return {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")


@api_view(["GET"])
@permission_classes([is_role("schooladmin", "teacher", "parent", "student")])
def get_student_progress(request, student_id=None):
    target_id = student_id or str(request.user.id)
    stu = StudentProfile.objects.filter(user_id=target_id).first()
    if not stu:
        return fail("Student not found.", 404)

    results = list(
        Result.objects.filter(student=stu)
        .select_related("exam__created_by", "test__subject", "exam_subject__subject")
        .order_by("-created_at")
    )

    subj_map = {}
    for r in results:
        if r.exam:
            subj = r.exam.subject
        elif r.test:
            subj = r.test.subject.name
        elif r.exam_subject:
            subj = r.exam_subject.subject.name
        else:
            subj = "General"
        subj_map.setdefault(subj, []).append(r.percentage)

    subject_data = [
        {
            "subject": subj,
            "score": round(sum(scores) / len(scores)),
            "classAvg": 0,
            "grade": _calc_grade(round(sum(scores) / len(scores))),
        }
        for subj, scores in subj_map.items()
    ]

    avg_score = round(sum(r.percentage for r in results) / len(results)) if results else 0
    overall_gpa = f"{avg_score / 10:.2f}"

    remarks = [
        {
            "date": (r.updated_at or r.created_at).date().isoformat(),
            "teacher": (r.exam.created_by.name if r.exam and r.exam.created_by else "Teacher"),
            "subject": (r.exam.subject if r.exam else "General"),
            "remark": r.remarks,
            "positive": r.is_passed,
        }
        for r in results
        if r.remarks and r.remarks.strip()
    ][:6]

    year = timezone.localdate().year
    att_records = AttendanceRecord.objects.filter(student=stu, date__year=year)
    monthly = {}
    for rec in att_records:
        m = rec.date.month - 1
        bucket = monthly.setdefault(m, {"present": 0, "total": 0})
        bucket["total"] += 1
        if rec.status in ("present", "late"):
            bucket["present"] += 1

    performance_trend = [
        {
            "month": MONTHS_SHORT[m],
            "score": round((v["present"] / v["total"]) * 100) if v["total"] > 0 else 0,
        }
        for m, v in sorted(monthly.items())
    ]

    rank = "—"
    if results and stu.class_name and stu.section:
        cm_avgs = (
            Result.objects.filter(
                school=stu.school,
                student__class_name=stu.class_name,
                student__section=stu.section,
            )
            .exclude(student=stu)
            .values("student_id")
            .annotate(avg_pct=Avg("percentage"))
        )
        higher = sum(1 for row in cm_avgs if (row["avg_pct"] or 0) > avg_score)
        pos = higher + 1
        rank = f"{pos}{_ordinal(pos)}"

    return ok(
        data={
            "overallGPA": overall_gpa,
            "rank": rank,
            "subjectCount": len(subject_data),
            "avgScore": f"{avg_score}%",
            "performanceTrend": performance_trend,
            "subjectData": subject_data,
            "remarks": remarks,
            "hasResults": len(results) > 0,
        }
    )
