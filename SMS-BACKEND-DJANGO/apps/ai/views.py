from datetime import date
import json
import re
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from apps.accounts.models import StudentProfile, TeacherProfile
from apps.ai.client import groq_chat
from apps.attendance.models import AttendanceEntry, AttendanceRecord
from apps.exams.models import Result
from apps.fees.models import FeePayment
from core.permissions import is_role
from core.responses import fail, ok


def _check_student_ai(user):
    if user.role == "student" and not user.student_profile.can_use_ai:
        return fail("AI access has been disabled for your account.", 403)
    return None


@api_view(["POST"])
@permission_classes([is_role("student", "teacher", "schooladmin")])
def study_assistant(request):
    denied = _check_student_ai(request.user)
    if denied:
        return denied

    question = (request.data.get("question") or "").strip()
    subject = request.data.get("subject")
    history = request.data.get("conversationHistory") or []
    school_context = request.data.get("schoolContext") or ""
    if not question:
        return fail("Question required.", 400)

    is_admin = subject == "school management"
    if is_admin:
        system_prompt = (
            "You are a helpful school management AI assistant for the school admin. "
            "Respond naturally to greetings and general conversation. "
            "When asked about school data (students, fees, attendance, teachers, classes, results), "
            "answer directly and specifically using the live school data provided below. "
            "Always mention names, amounts, and specific details from the data. "
            "Never say data is unavailable if it is present in the school data section.\n\n"
            + str(school_context)
        )
    else:
        system_prompt = (
            "You are a friendly and helpful school study assistant for students in India. "
            "Answer questions clearly, use simple language, and give examples. "
            "Subject context: " + (subject or "General")
        )

    messages = [{"role": "system", "content": system_prompt}, *history, {"role": "user", "content": question}]
    try:
        answer = groq_chat(messages, 2000 if is_admin else 800)
        return ok(answer=answer, subject=subject)
    except Exception as exc:
        return fail(str(exc), 500)


@api_view(["POST"])
@permission_classes([is_role("teacher", "schooladmin")])
def generate_lesson_plan(request):
    subject = request.data.get("subject") or ""
    topic = request.data.get("topic") or ""
    cls = request.data.get("class") or ""
    duration = request.data.get("duration") or "45 minutes"
    objectives = request.data.get("objectives") or "As per standard curriculum"
    prompt = (
        f"Create a detailed 5-day lesson plan for:\n"
        f"- Subject: {subject}\n- Topic: {topic}\n- Class: {cls}\n"
        f"- Duration per class: {duration}\n- Learning objectives: {objectives}\n\n"
        "Include: Day-wise activities, teaching methods, materials needed, homework, assessment methods. Format clearly."
    )
    try:
        plan = groq_chat([{"role": "user", "content": prompt}], 1500)
        return ok(lessonPlan=plan)
    except Exception as exc:
        return fail(str(exc), 500)


@api_view(["POST"])
@permission_classes([is_role("teacher", "schooladmin")])
def generate_report_card_comment(request):
    prompt = (
        f"Write a professional, encouraging report card comment for:\n"
        f"- Student: {request.data.get('studentName')}, Class: {request.data.get('class')}\n"
        f"- Average marks: {request.data.get('avgPercentage')}%\n"
        f"- Attendance: {request.data.get('attendance')}%\n"
        f"- Subject performance: {json.dumps(request.data.get('subjects') or {})}\n"
        f"- Behaviour: {request.data.get('behaviour') or 'Good'}\n\n"
        "Write 3-4 sentences. Be specific, constructive, and encouraging. Include areas of strength and improvement."
    )
    try:
        comment = groq_chat([{"role": "user", "content": prompt}], 300)
        return ok(comment=comment)
    except Exception as exc:
        return fail(str(exc), 500)


@api_view(["POST"])
@permission_classes([is_role("schooladmin", "teacher")])
def generate_notice(request):
    prompt = (
        f"Write a formal school notice for:\n"
        f"- School: {request.data.get('schoolName') or 'Our School'}\n"
        f"- Topic: {request.data.get('topic')}\n"
        f"- Category: {request.data.get('category') or 'general'}\n"
        f"- Key details: {request.data.get('details') or ''}\n\n"
        "Format: Title, Date, Body (2-3 paragraphs), Closing. Keep it professional and clear."
    )
    try:
        notice = groq_chat([{"role": "user", "content": prompt}], 500)
        return ok(notice=notice)
    except Exception as exc:
        return fail(str(exc), 500)


@api_view(["GET"])
@permission_classes([is_role("schooladmin", "teacher")])
def get_student_risk_analysis(request):
    school = request.school
    students = list(StudentProfile.objects.filter(school=school, user__is_active=True).select_related("user"))
    results = list(Result.objects.filter(school=school))
    att_recs = list(AttendanceRecord.objects.filter(school=school))

    res_by_stu = {}
    for r in results:
        res_by_stu.setdefault(r.student_id, []).append(r.percentage)
    att_by_stu = {}
    for a in att_recs:
        b = att_by_stu.setdefault(a.student_id, {"present": 0, "total": 0})
        b["total"] += 1
        if a.status in ("present", "late"):
            b["present"] += 1

    stats = []
    for s in students:
        s_res = res_by_stu.get(s.id, [])
        avg_perc = round(sum(s_res) / len(s_res)) if s_res else None
        att_b = att_by_stu.get(s.id)
        att_pct = round((att_b["present"] / att_b["total"]) * 100) if att_b and att_b["total"] > 0 else None
        stats.append(
            {
                "name": s.user.name,
                "studentId": s.student_id,
                "class": s.class_name,
                "avgMarks": avg_perc,
                "attendance": att_pct,
                "streakDays": s.streak_days,
            }
        )

    at_risk = [
        s
        for s in stats
        if (s["avgMarks"] is not None and s["avgMarks"] < 40)
        or (s["attendance"] is not None and s["attendance"] < 75)
    ]
    if not at_risk:
        return ok(
            message="All students performing well!",
            atRisk=[],
            insights="No at-risk students detected currently.",
        )

    prompt = (
        f"Analyze these at-risk students and give brief insights and recommendations:\n"
        f"{json.dumps(at_risk[:10], indent=2)}\n\n"
        "Provide: 1) Overall pattern 2) Top 3 recommendations for teachers 3) Parent engagement suggestions. Keep concise."
    )
    try:
        insights = groq_chat([{"role": "user", "content": prompt}], 600)
        return ok(atRiskCount=len(at_risk), atRisk=at_risk, insights=insights)
    except Exception as exc:
        return fail(str(exc), 500)


@api_view(["GET"])
@permission_classes([is_role("teacher", "schooladmin")])
def get_class_health_score(request):
    cls = request.query_params.get("class") or ""
    students = list(StudentProfile.objects.filter(school=request.school, class_name=cls, user__is_active=True))
    stu_ids = [s.id for s in students]
    results = list(Result.objects.filter(school=request.school, student_id__in=stu_ids))
    avg_marks = round(sum(r.percentage for r in results) / len(results)) if results else 0

    att_recs = list(AttendanceRecord.objects.filter(school=request.school, student_id__in=stu_ids))
    if att_recs:
        total_rec = len(att_recs)
        total_pres = sum(1 for r in att_recs if r.status in ("present", "late"))
    else:
        entries = list(AttendanceEntry.objects.filter(session__school=request.school, student_id__in=stu_ids))
        total_rec = len(entries)
        total_pres = sum(1 for e in entries if e.status == "present")

    att_pct = round((total_pres / total_rec) * 100) if total_rec > 0 else 0
    health_score = round((avg_marks * 0.6) + (att_pct * 0.4))

    prompt = (
        f"A class has: avg marks {avg_marks}%, attendance {att_pct}%, health score {health_score}/100.\n"
        "Give a 2-sentence assessment and one actionable tip for the teacher."
    )
    try:
        assessment = groq_chat([{"role": "user", "content": prompt}], 200)
        return ok(
            **{"class": cls},
            healthScore=health_score,
            avgMarks=avg_marks,
            attendancePct=att_pct,
            assessment=assessment,
        )
    except Exception as exc:
        return fail(str(exc), 500)


@api_view(["POST"])
@permission_classes([is_role("student", "teacher", "schooladmin")])
def generate_quiz(request):
    denied = _check_student_ai(request.user)
    if denied:
        return denied
    count = request.data.get("count") or 5
    prompt = (
        f"Generate {count} multiple choice questions for:\n"
        f"- Subject: {request.data.get('subject')}, Topic: {request.data.get('topic')}, Class: {request.data.get('class')}\n\n"
        'Format as JSON array: [{"question":"...","options":["A)...","B)...","C)...","D)..."],"correct":"A","explanation":"..."}]\n'
        "Return ONLY the JSON array, no extra text."
    )
    try:
        raw = groq_chat([{"role": "user", "content": prompt}], 1200)
        cleaned = re.sub(r"```json|```", "", raw).strip()
        try:
            questions = json.loads(cleaned)
        except ValueError:
            questions = raw
        return ok(questions=questions)
    except Exception as exc:
        return fail(str(exc), 500)


@api_view(["POST"])
@permission_classes([is_role("student", "teacher", "schooladmin")])
def generate_summary(request):
    denied = _check_student_ai(request.user)
    if denied:
        return denied
    text = (request.data.get("text") or "").strip()
    subject = request.data.get("subject") or ""
    if not text:
        return fail("Text required.", 400)
    prompt = (
        f"Summarize this {subject} content in simple bullet points for a school student:\n"
        f"{text[:3000]}\n\n"
        "Give: Key points, Important terms, Remember section. Keep student-friendly."
    )
    try:
        summary = groq_chat([{"role": "user", "content": prompt}], 600)
        return ok(summary=summary)
    except Exception as exc:
        return fail(str(exc), 500)


@api_view(["GET"])
@permission_classes([is_role("schooladmin")])
def predict_fee_defaults(request):
    pending_fees = list(
        FeePayment.objects.filter(school=request.school, status__in=["pending", "overdue"])
        .select_related("student__user")
        .order_by("due_date")[:20]
    )
    if not pending_fees:
        return ok(message="No pending fees.", prediction="All fees collected!")

    today = timezone.localdate()
    data = [
        {
            "student": f.student.user.name if f.student else "",
            "class": f.student.class_name if f.student else "",
            "amount": float(f.amount),
            "daysOverdue": max(0, (today - f.due_date).days) if f.due_date else 0,
        }
        for f in pending_fees
    ]
    prompt = (
        f"Analyze these pending school fees and predict risk. Data: {json.dumps(data[:10])}\n"
        "Give: 1) High-risk cases 2) Collection strategy 3) Parent communication suggestion. Be brief."
    )
    try:
        prediction = groq_chat([{"role": "user", "content": prompt}], 400)
        return ok(pendingCount=len(pending_fees), prediction=prediction)
    except Exception as exc:
        return fail(str(exc), 500)


@api_view(["POST"])
@permission_classes([is_role("student")])
def get_study_tips(request):
    denied = _check_student_ai(request.user)
    if denied:
        return denied
    student_class = request.data.get("studentClass") or "10"
    subject = request.data.get("subject") or "all subjects"
    exam_date = request.data.get("examDate")
    prompt = (
        f"Give 5 practical study tips for a Class {student_class} student:\n"
        f"- Subject: {subject}\n"
        f"- {'Exam in: ' + str(exam_date) if exam_date else 'General tips'}\n\n"
        "Tips should be actionable, motivating, and India-exam focused."
    )
    try:
        tips = groq_chat([{"role": "user", "content": prompt}], 400)
        return ok(tips=tips)
    except Exception as exc:
        return fail(str(exc), 500)


@api_view(["GET"])
@permission_classes([is_role("schooladmin", "teacher", "parent")])
def generate_parent_summary(request, student_id):
    stu = StudentProfile.objects.select_related("user").filter(user_id=student_id).first()
    if not stu:
        return fail("Student not found.", 404)
    results = list(Result.objects.filter(student=stu).order_by("-created_at")[:5])
    avg_marks = round(sum(r.percentage for r in results) / len(results)) if results else None
    badges_str = ", ".join(stu.badges or []) or "None yet"

    prompt = (
        f"Write a friendly weekly progress summary for parents:\n"
        f"- Student: {stu.user.name}, Class: {stu.class_name}\n"
        f"- Attendance streak: {stu.streak_days} days\n"
        f"- Recent avg marks: {avg_marks if avg_marks is not None else 'No data'}%\n"
        f"- Points earned: {stu.points}\n"
        f"- Badges: {badges_str}\n\n"
        "Write in friendly Hindi-English mix OR pure English. 3-4 sentences. Be encouraging."
    )
    try:
        summary = groq_chat([{"role": "user", "content": prompt}], 300)
        return ok(summary=summary, student={"name": stu.user.name, "class": stu.class_name})
    except Exception as exc:
        return fail(str(exc), 500)


@api_view(["GET"])
@permission_classes([is_role("schooladmin")])
def get_school_context(request):
    school = request.school
    today = timezone.localdate()
    month_start = date(today.year, today.month, 1)

    students = list(StudentProfile.objects.filter(school=school, user__is_active=True).select_related("user"))
    teachers = list(TeacherProfile.objects.filter(school=school, user__is_active=True).select_related("user"))
    month_att = list(AttendanceRecord.objects.filter(school=school, date__gte=month_start))
    fees = list(FeePayment.objects.filter(school=school).select_related("student__user"))
    results = list(Result.objects.filter(school=school, is_published=True).select_related("student__user"))

    student_meta = {}
    class_map = {}
    for s in students:
        cls = s.class_name or "Unknown"
        key = f"{cls}{'-' + s.section if s.section else ''}"
        student_meta[s.id] = {"key": key, "name": s.user.name, "class": cls, "section": s.section or ""}
        bucket = class_map.setdefault(
            key,
            {
                "className": key,
                "studentNames": [],
                "presentDays": 0,
                "totalAttendanceDays": 0,
                "pendingFees": 0.0,
                "pendingFeeNames": set(),
                "markSum": 0,
                "markCount": 0,
            },
        )
        bucket["studentNames"].append(s.user.name)

    stu_att_map = {}
    for a in month_att:
        meta = student_meta.get(a.student_id)
        if not meta:
            continue
        bucket = class_map[meta["key"]]
        bucket["totalAttendanceDays"] += 1
        if a.status == "present":
            bucket["presentDays"] += 1
        sb = stu_att_map.setdefault(
            a.student_id, {"present": 0, "total": 0, "name": meta["name"], "class": meta["class"]}
        )
        sb["total"] += 1
        if a.status == "present":
            sb["present"] += 1

    pending_by_stu = {}
    for f in fees:
        if not f.student:
            continue
        cls = f.student.class_name or "Unknown"
        sec = f.student.section or ""
        key = f"{cls}{'-' + sec if sec else ''}"
        if f.status != "paid":
            amt = max(0.0, float(f.amount - f.paid_amount))
            if key in class_map:
                class_map[key]["pendingFees"] += amt
                class_map[key]["pendingFeeNames"].add(f.student.user.name)
            pb = pending_by_stu.setdefault(
                f.student_id,
                {"name": f.student.user.name, "class": cls, "section": sec, "amount": 0.0, "items": []},
            )
            pb["amount"] += amt
            if f.title:
                pb["items"].append(f"{f.title}: ₹{round(amt)}")

    for r in results:
        if not r.student:
            continue
        cls = r.student.class_name or "Unknown"
        sec = r.student.section or ""
        key = f"{cls}{'-' + sec if sec else ''}"
        if key in class_map:
            class_map[key]["markSum"] += r.percentage
            class_map[key]["markCount"] += 1

    class_summary = [
        {
            "class": c["className"],
            "students": len(c["studentNames"]),
            "studentNames": c["studentNames"],
            "attendancePct": (
                round((c["presentDays"] / c["totalAttendanceDays"]) * 100)
                if c["totalAttendanceDays"] > 0
                else None
            ),
            "pendingFees": round(c["pendingFees"]),
            "pendingFeeCount": len(c["pendingFeeNames"]),
            "pendingFeeStudentNames": list(c["pendingFeeNames"]),
            "avgMarks": round(c["markSum"] / c["markCount"]) if c["markCount"] > 0 else None,
        }
        for c in class_map.values()
    ]

    pending_students = sorted(
        [{**p, "amount": round(p["amount"])} for p in pending_by_stu.values()],
        key=lambda x: x["amount"],
        reverse=True,
    )
    low_attendance = sorted(
        [
            {"name": s["name"], "class": s["class"], "pct": round((s["present"] / s["total"]) * 100)}
            for s in stu_att_map.values()
            if s["total"] > 0 and round((s["present"] / s["total"]) * 100) < 75
        ],
        key=lambda x: x["pct"],
    )

    total_pending = sum(p["amount"] for p in pending_students)
    total_collected = sum(float(f.paid_amount) for f in fees if f.status == "paid")

    return ok(
        data={
            "totalStudents": len(students),
            "totalTeachers": len(teachers),
            "totalClasses": len(class_map),
            "totalPending": round(total_pending),
            "totalCollected": round(total_collected),
            "currentMonth": today.strftime("%B %Y"),
            "allStudents": [
                {
                    "name": s.user.name,
                    "class": s.class_name or "Unknown",
                    "section": s.section or "",
                    "studentId": s.student_id,
                    "rollNumber": s.roll_number,
                }
                for s in students
            ],
            "allTeachers": [
                {
                    "name": t.user.name,
                    "designation": t.designation or "Teacher",
                    "subjects": t.subjects or [],
                }
                for t in teachers
            ],
            "classSummary": class_summary,
            "pendingFeeStudents": pending_students,
            "lowAttendanceStudents": low_attendance,
        }
    )
