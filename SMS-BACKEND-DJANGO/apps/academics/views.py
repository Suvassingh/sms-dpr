from django.db import transaction
from django.db.models import Max
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView
from apps.accounts.models import SchoolClass, StudentProfile, TeacherProfile
from apps.academics.models import SchoolPeriod, Subject, TimetableEntry
from apps.academics.serializers import serialize_period, serialize_subject, serialize_timetable_entry
from core.permissions import is_role
from core.responses import fail, ok


# ── SUBJECTS ─────────────────────────────────────────────────────────────
@api_view(["GET"])
@permission_classes([is_role("student")])
def get_my_class_subjects(request):
    sp = request.user.student_profile
    cls = SchoolClass.objects.filter(
        school=request.school,
        name=sp.class_name,
        section=(sp.section or "").upper(),
    ).first()
    if not cls:
        return ok(data=[])
    data = [
        {"_id": str(s.id), "id": str(s.id), "name": s.name, "code": s.code}
        for s in cls.assigned_subjects.all()
    ]
    return ok(data=data)


@api_view(["GET"])
@permission_classes([is_role("schooladmin", "teacher")])
def get_subjects_by_class(request, class_id):
    cls = SchoolClass.objects.filter(id=class_id, school=request.school).first()
    if not cls:
        return fail("Class not found.", 404)
    data = [serialize_subject(s) for s in cls.assigned_subjects.all()]
    return ok(data=data)


class SubjectListCreateView(APIView):
    permission_classes = [is_role("schooladmin")]

    def get(self, request):
        subjects = Subject.objects.filter(school=request.school).order_by("-created_at")
        return ok(data=[serialize_subject(s) for s in subjects])

    def post(self, request):
        name = (request.data.get("name") or "").strip()
        code = (request.data.get("code") or "").strip().upper()
        description = (request.data.get("description") or "").strip()
        if not name or not code:
            return fail("Name and code are required.", 400)
        if Subject.objects.filter(school=request.school, code=code).exists():
            return fail("Subject code already exists.", 400)
        subject = Subject.objects.create(
            school=request.school, name=name, code=code, description=description
        )
        return ok(data=serialize_subject(subject), message="Subject created.", status_code=201)


class SubjectDetailView(APIView):
    permission_classes = [is_role("schooladmin")]

    def put(self, request, pk):
        subject = Subject.objects.filter(id=pk, school=request.school).first()
        if not subject:
            return fail("Subject not found.", 404)
        code = request.data.get("code")
        if code:
            norm_code = code.strip().upper()
            if Subject.objects.filter(school=request.school, code=norm_code).exclude(id=pk).exists():
                return fail("Subject code already exists.", 400)
            subject.code = norm_code
        if "name" in request.data and request.data["name"] is not None:
            subject.name = request.data["name"].strip()
        if "description" in request.data and request.data["description"] is not None:
            subject.description = request.data["description"].strip()
        subject.save()
        return ok(data=serialize_subject(subject), message="Subject updated.")

    def delete(self, request, pk):
        subject = Subject.objects.filter(id=pk, school=request.school).first()
        if not subject:
            return fail("Subject not found.", 404)
        subject.delete()
        return ok(message="Subject deleted.")


@api_view(["POST"])
@permission_classes([is_role("schooladmin")])
def assign_to_class(request):
    class_id = request.data.get("classId")
    subject_ids = request.data.get("subjectIds")
    if not class_id or not isinstance(subject_ids, list) or len(subject_ids) == 0:
        return fail("classId and subjectIds[] are required.", 400)
    cls = SchoolClass.objects.filter(id=class_id, school=request.school).first()
    if not cls:
        return fail("Class not found.", 404)
    subjects = Subject.objects.filter(id__in=subject_ids, school=request.school)
    cls.assigned_subjects.add(*subjects)
    return ok(message="Subjects assigned to class.")


@api_view(["POST"])
@permission_classes([is_role("schooladmin")])
def bulk_assign_subjects(request):
    class_ids = request.data.get("classIds")
    subject_ids = request.data.get("subjectIds")
    if not isinstance(class_ids, list) or not class_ids or not isinstance(subject_ids, list) or not subject_ids:
        return fail("classIds[] and subjectIds[] are required.", 400)
    classes = SchoolClass.objects.filter(id__in=class_ids, school=request.school)
    subjects = list(Subject.objects.filter(id__in=subject_ids, school=request.school))
    for cls in classes:
        cls.assigned_subjects.add(*subjects)
    return ok(message=f"{len(subject_ids)} subject(s) assigned to {len(class_ids)} class(es).")


@api_view(["DELETE"])
@permission_classes([is_role("schooladmin")])
def unassign_from_class(request):
    class_id = request.data.get("classId") or request.query_params.get("classId")
    subject_id = request.data.get("subjectId") or request.query_params.get("subjectId")
    if not class_id or not subject_id:
        return fail("classId and subjectId are required.", 400)
    cls = SchoolClass.objects.filter(id=class_id, school=request.school).first()
    if not cls:
        return fail("Class not found.", 404)
    cls.assigned_subjects.remove(subject_id)
    return ok(message="Subject removed from class.")


@api_view(["GET"])
@permission_classes([is_role("schooladmin")])
def get_subject_assignments(request):
    classes = (
        SchoolClass.objects.filter(school=request.school)
        .prefetch_related("assigned_subjects")
        .order_by("name", "section")
    )
    data = [
        {
            "_id": str(c.id),
            "id": str(c.id),
            "name": c.name,
            "section": c.section,
            "assignedSubjects": [serialize_subject(s) for s in c.assigned_subjects.all()],
        }
        for c in classes
    ]
    return ok(data=data)


# ── PERIODS ──────────────────────────────────────────────────────────────
def _recompute_period_numbers(school):
    periods = SchoolPeriod.objects.filter(school=school).order_by("order", "created_at")
    num = 1
    for p in periods:
        new_num = None if p.is_break else num
        if not p.is_break:
            num += 1
        if p.period_number != new_num:
            p.period_number = new_num
            p.save(update_fields=["period_number"])


class PeriodListCreateView(APIView):
    def get_permissions(self):
        if self.request.method == "GET":
            return [IsAuthenticated()]
        return [is_role("schooladmin")()]

    def get(self, request):
        periods = SchoolPeriod.objects.filter(school=request.school).order_by("order")
        return ok(data=[serialize_period(p) for p in periods])

    def post(self, request):
        label = (request.data.get("label") or "").strip()
        start_time = request.data.get("startTime") or ""
        end_time = request.data.get("endTime") or ""
        is_break = bool(request.data.get("isBreak", False))
        if not label or not start_time or not end_time:
            return fail("label, startTime, endTime required.", 400)

        with transaction.atomic():
            last_order = SchoolPeriod.objects.filter(school=request.school).aggregate(m=Max("order"))["m"] or 0
            period = SchoolPeriod.objects.create(
                school=request.school,
                label=label,
                start_time=start_time,
                end_time=end_time,
                is_break=is_break,
                order=last_order + 1,
            )
            _recompute_period_numbers(request.school)
            period.refresh_from_db()
        return ok(data=serialize_period(period), status_code=201)


class PeriodDetailView(APIView):
    permission_classes = [is_role("schooladmin")]

    def put(self, request, pk):
        period = SchoolPeriod.objects.filter(id=pk, school=request.school).first()
        if not period:
            return fail("Period not found.", 404)
        with transaction.atomic():
            if "label" in request.data and request.data["label"] is not None:
                period.label = request.data["label"].strip()
            if "startTime" in request.data and request.data["startTime"] is not None:
                period.start_time = request.data["startTime"]
            if "endTime" in request.data and request.data["endTime"] is not None:
                period.end_time = request.data["endTime"]
            if "isBreak" in request.data and request.data["isBreak"] is not None:
                period.is_break = bool(request.data["isBreak"])
            if "order" in request.data and request.data["order"] is not None:
                period.order = int(request.data["order"])
            period.save()
            _recompute_period_numbers(request.school)
            period.refresh_from_db()
        return ok(data=serialize_period(period))

    def delete(self, request, pk):
        period = SchoolPeriod.objects.filter(id=pk, school=request.school).first()
        if not period:
            return fail("Period not found.", 404)
        with transaction.atomic():
            period.delete()
            _recompute_period_numbers(request.school)
        return ok(message="Period deleted.")


# ── TIMETABLE ────────────────────────────────────────────────────────────
@api_view(["POST"])
@permission_classes([is_role("schooladmin")])
def upsert_timetable_entry(request):
    class_id = request.data.get("classId")
    teacher_id = request.data.get("teacherId") or None
    day = request.data.get("day")
    period_number = request.data.get("periodNumber")
    subject = (request.data.get("subject") or "").strip()
    start_time = request.data.get("startTime") or ""
    end_time = request.data.get("endTime") or ""

    if not class_id or not day or not period_number or not subject:
        return fail("classId, day, periodNumber, subject required.", 400)
    try:
        p_num = int(period_number)
    except (TypeError, ValueError):
        return fail("periodNumber must be >= 1.", 400)
    if p_num < 1:
        return fail("periodNumber must be >= 1.", 400)

    cls = SchoolClass.objects.filter(id=class_id, school=request.school).first()
    if not cls:
        return fail("Class not found.", 404)

    teacher = None
    if teacher_id:
        teacher = TeacherProfile.objects.filter(user_id=teacher_id, school=request.school).first()

    if not start_time or not end_time:
        sp = SchoolPeriod.objects.filter(school=request.school, period_number=p_num, is_break=False).first()
        if sp:
            start_time = start_time or sp.start_time
            end_time = end_time or sp.end_time

    entry, _ = TimetableEntry.objects.update_or_create(
        school=request.school,
        class_ref=cls,
        day=day,
        period_number=p_num,
        defaults={
            "teacher": teacher,
            "subject": subject,
            "start_time": start_time,
            "end_time": end_time,
        },
    )
    entry = TimetableEntry.objects.select_related("teacher__user", "class_ref").get(pk=entry.pk)
    return ok(data=serialize_timetable_entry(entry, populate_teacher=True, populate_class=True))


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def get_class_timetable(request, class_id):
    entries = (
        TimetableEntry.objects.filter(school=request.school, class_ref_id=class_id)
        .select_related("teacher__user")
        .order_by("day", "period_number")
    )
    return ok(data=[serialize_timetable_entry(e, populate_teacher=True) for e in entries])


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def get_teacher_timetable(request, teacher_id):
    entries = (
        TimetableEntry.objects.filter(school=request.school, teacher__user_id=teacher_id)
        .select_related("class_ref")
        .order_by("day", "period_number")
    )
    return ok(data=[serialize_timetable_entry(e, populate_class=True) for e in entries])


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def get_student_timetable(request, student_id):
    student = StudentProfile.objects.filter(user_id=student_id, school=request.school).first()
    if not student:
        return fail("Student not found.", 404)
    cls_qs = SchoolClass.objects.filter(school=request.school, name=student.class_name)
    if student.section:
        cls_qs = cls_qs.filter(section=student.section.upper())
    cls = cls_qs.first()
    if not cls:
        return fail("Class not found for student.", 404)

    entries = (
        TimetableEntry.objects.filter(school=request.school, class_ref=cls)
        .select_related("teacher__user")
        .order_by("day", "period_number")
    )
    return ok(data=[serialize_timetable_entry(e, populate_teacher=True) for e in entries])


@api_view(["DELETE"])
@permission_classes([is_role("schooladmin")])
def delete_timetable_entry(request, pk):
    entry = TimetableEntry.objects.filter(id=pk, school=request.school).first()
    if not entry:
        return fail("Entry not found.", 404)
    entry.delete()
    return ok(message="Entry deleted.")
