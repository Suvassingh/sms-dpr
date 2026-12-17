from datetime import date
from django.db import transaction
from django.db.models import F
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView
from apps.accounts.models import SchoolClass, StudentProfile
from apps.accounts.serializers import serialize_student
from apps.exams.models import Exam, ExamSubject, Result, ScheduledExam, Test
from apps.exams.serializers import passing_marks_for, serialize_exam, serialize_result
from core.permissions import has_teacher_perm, is_role
from core.responses import fail, ok


def _parse_date(val) -> date:
    if isinstance(val, date):
        return val
    return date.fromisoformat(str(val)[:10])


def _award_result_points(student_profile: StudentProfile, percentage: int):
    if percentage >= 90:
        badges = list(student_profile.badges or [])
        if "Top Scorer" not in badges:
            badges.append("Top Scorer")
        StudentProfile.objects.filter(pk=student_profile.pk).update(
            points=F("points") + 20, badges=badges
        )
    elif percentage >= 75:
        StudentProfile.objects.filter(pk=student_profile.pk).update(points=F("points") + 10)


class ExamListCreateView(APIView):
    def get_permissions(self):
        if self.request.method == "POST":
            return [is_role("schooladmin", "teacher")(), has_teacher_perm("canCreateExam")()]
        return [IsAuthenticated()]

    def get(self, request):
        qs = Exam.objects.filter(school=request.school).select_related("created_by__teacher_profile").order_by("date")
        if request.query_params.get("class"):
            qs = qs.filter(class_name=request.query_params["class"])
        if request.query_params.get("subject"):
            qs = qs.filter(subject=request.query_params["subject"])
        if request.query_params.get("status"):
            qs = qs.filter(status=request.query_params["status"])
        return ok(data=[serialize_exam(e) for e in qs])

    def post(self, request):
        exam = Exam.objects.create(
            school=request.school,
            title=request.data.get("title") or "",
            class_name=request.data.get("class") or "",
            section=request.data.get("section") or "",
            subject=request.data.get("subject") or "",
            date=_parse_date(request.data.get("date")),
            start_time=request.data.get("startTime") or "",
            end_time=request.data.get("endTime") or "",
            total_marks=int(request.data.get("totalMarks") or 100),
            passing_marks=int(request.data.get("passingMarks") or 33),
            exam_type=request.data.get("examType") or "unit-test",
            instructions=request.data.get("instructions") or "",
            created_by=request.user,
            status="upcoming",
        )
        return ok(data=serialize_exam(exam), message="Exam created.", status_code=201)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def get_upcoming_exams(request):
    today = timezone.localdate()
    class_id = None
    if request.user.role == "student":
        sp = request.user.student_profile
        if sp.class_name:
            cls_qs = SchoolClass.objects.filter(school=request.school, name=sp.class_name)
            if sp.section:
                cls_qs = cls_qs.filter(section=sp.section.upper())
            cls = cls_qs.first()
            class_id = cls.id if cls else None

    test_qs = Test.objects.filter(school=request.school, date__gte=today, status="upcoming").select_related(
        "class_ref", "subject"
    )
    se_qs = (
        ScheduledExam.objects.filter(school=request.school, end_date__gte=today)
        .exclude(status="completed")
        .select_related("class_ref")
    )
    if class_id:
        test_qs = test_qs.filter(class_ref_id=class_id)
        se_qs = se_qs.filter(class_ref_id=class_id)

    tests = list(test_qs.order_by("date")[:10])
    scheduled = list(se_qs.order_by("start_date")[:10])

    se_ids = [e.id for e in scheduled]
    es_docs = (
        ExamSubject.objects.filter(exam_id__in=se_ids).select_related("subject").order_by("date")
        if se_ids
        else []
    )
    subjects_by_exam = {}
    for es in es_docs:
        subjects_by_exam.setdefault(str(es.exam_id), []).append(es)

    items = []
    for t in tests:
        items.append(
            {
                "_id": str(t.id),
                "title": t.title,
                "subject": t.subject.name,
                "subjectCode": t.subject.code,
                "date": t.date.isoformat(),
                "examType": "test",
                "class": t.class_ref.name,
                "section": t.class_ref.section,
                "status": t.status,
                "totalMarks": t.total_marks,
                "passingMarks": passing_marks_for(t.total_marks),
                "duration": t.duration,
                "description": t.description,
                "source": "test",
                "subjects": [],
            }
        )
    for e in scheduled:
        items.append(
            {
                "_id": str(e.id),
                "title": e.title,
                "subject": "",
                "subjectCode": "",
                "date": e.start_date.isoformat(),
                "endDate": e.end_date.isoformat(),
                "examType": e.exam_type,
                "class": e.class_ref.name,
                "section": e.class_ref.section,
                "status": e.status,
                "description": e.description,
                "source": "scheduledExam",
                "subjects": [
                    {
                        "_id": str(es.id),
                        "subject": es.subject.name,
                        "subjectCode": es.subject.code,
                        "date": es.date.isoformat(),
                        "totalMarks": es.total_marks,
                        "passingMarks": passing_marks_for(es.total_marks),
                        "duration": es.duration,
                    }
                    for es in subjects_by_exam.get(str(e.id), [])
                ],
            }
        )
    items.sort(key=lambda x: x["date"])
    return ok(data=items[:30])


@api_view(["POST"])
@permission_classes([is_role("schooladmin", "teacher"), has_teacher_perm("canEnterMarks")])
def enter_marks(request):
    exam_id = request.data.get("examId")
    results = request.data.get("results") or []
    exam = Exam.objects.filter(id=exam_id, school=request.school).first()
    if not exam:
        return fail("Exam not found.", 404)

    saved_count = 0
    with transaction.atomic():
        for r in results:
            sp = StudentProfile.objects.filter(user_id=r["student"], school=request.school).first()
            if not sp:
                continue
            existing = Result.objects.filter(exam=exam, student=sp).first()
            if existing:
                existing.marks_obtained = float(r["marksObtained"])
                existing.remarks = r.get("remarks") or ""
                existing.total_marks = exam.total_marks
                existing.entered_by = request.user
                existing.save()
            else:
                res_obj = Result.objects.create(
                    school=request.school,
                    source_type="exam",
                    exam=exam,
                    student=sp,
                    marks_obtained=float(r["marksObtained"]),
                    total_marks=exam.total_marks,
                    remarks=r.get("remarks") or "",
                    entered_by=request.user,
                )
                _award_result_points(sp, res_obj.percentage)
            saved_count += 1
        exam.status = "completed"
        exam.save(update_fields=["status"])
    return ok(message="Marks entered.", count=saved_count)


@api_view(["GET"])
@permission_classes([is_role("schooladmin", "teacher", "student", "parent")])
def get_student_results(request, student_id=None):
    target_id = student_id or str(request.user.id)
    qs = (
        Result.objects.filter(student__user_id=target_id, school=request.school)
        .select_related("exam", "test__subject", "scheduled_exam", "exam_subject__subject")
        .order_by("-created_at")
    )
    if request.user.role == "student":
        qs = qs.filter(is_published=True)
    items = [serialize_result(r) for r in qs]
    avg = round(sum(r["percentage"] for r in items) / len(items)) if items else 0
    return ok(data={"results": items, "averagePercentage": avg})


@api_view(["GET"])
@permission_classes([is_role("schooladmin", "teacher")])
def get_class_results(request, exam_id):
    qs = (
        Result.objects.filter(exam_id=exam_id, school=request.school)
        .select_related("student__user", "exam", "test__subject", "scheduled_exam", "exam_subject__subject")
        .order_by("-marks_obtained")
    )
    items = [serialize_result(r, include_student=True) for r in qs]
    passed = sum(1 for r in items if r["isPassed"])
    avg_pct = round(sum(r["percentage"] for r in items) / len(items)) if items else 0
    return ok(
        data={
            "results": items,
            "summary": {"total": len(items), "passed": passed, "failed": len(items) - passed, "avgPercentage": avg_pct},
        }
    )


@api_view(["GET"])
@permission_classes([is_role("schooladmin", "teacher"), has_teacher_perm("canEnterMarks")])
def get_class_students_for_entry(request, class_id):
    cls = SchoolClass.objects.filter(id=class_id, school=request.school).first()
    if not cls:
        return fail("Class not found.", 404)

    students = (
        StudentProfile.objects.filter(school=request.school, class_name=cls.name, section=cls.section)
        .select_related("user")
        .order_by("roll_number", "user__name")
    )
    source_type = request.query_params.get("sourceType")
    source_id = request.query_params.get("sourceId")
    exam_subject_id = request.query_params.get("examSubjectId")

    existing_results = []
    total_marks = 0
    source_title = ""

    if source_type == "test" and source_id:
        test = Test.objects.select_related("subject").filter(id=source_id, school=request.school).first()
        if not test:
            return fail("Test not found.", 404)
        total_marks = test.total_marks
        source_title = f"{test.title} ({test.subject.name})"
        existing_results = list(Result.objects.filter(school=request.school, source_type="test", test_id=source_id))
    elif source_type == "scheduledExam" and source_id and exam_subject_id:
        es = ExamSubject.objects.select_related("subject", "exam").filter(id=exam_subject_id).first()
        if not es:
            return fail("Exam subject not found.", 404)
        total_marks = es.total_marks
        source_title = f"{es.exam.title} — {es.subject.name}"
        existing_results = list(
            Result.objects.filter(
                school=request.school,
                source_type="scheduledExam",
                scheduled_exam_id=source_id,
                exam_subject_id=exam_subject_id,
            )
        )

    res_map = {str(r.student_id): serialize_result(r) for r in existing_results}
    data = [
        {
            "student": {
                "_id": str(s.user_id),
                "name": s.user.name,
                "studentId": s.student_id,
                "rollNumber": s.roll_number,
            },
            "result": res_map.get(str(s.id)),
        }
        for s in students
    ]
    return ok(data=data, totalMarks=total_marks, sourceTitle=source_title)


@api_view(["POST"])
@permission_classes([is_role("schooladmin", "teacher"), has_teacher_perm("canEnterMarks")])
def save_bulk_results(request):
    source_type = request.data.get("sourceType")
    source_id = request.data.get("sourceId")
    exam_subject_id = request.data.get("examSubjectId")
    total_marks = float(request.data.get("totalMarks") or 0)
    results = request.data.get("results") or []
    if not results:
        return fail("No results provided.", 400)

    saved_count = 0
    with transaction.atomic():
        for r in results:
            marks_val = r.get("marksObtained")
            if marks_val in ("", None):
                continue
            sp = StudentProfile.objects.filter(user_id=r["studentId"], school=request.school).first()
            if not sp:
                continue

            lookup = {"school": request.school, "student": sp, "source_type": source_type}
            if source_type == "test":
                lookup["test_id"] = source_id
            elif source_type == "scheduledExam":
                lookup["scheduled_exam_id"] = source_id
                lookup["exam_subject_id"] = exam_subject_id

            existing = Result.objects.filter(**lookup).first()
            if existing:
                existing.marks_obtained = float(marks_val)
                existing.total_marks = total_marks
                existing.remarks = r.get("remarks") or ""
                existing.entered_by = request.user
                existing.save()
            else:
                new_res = Result.objects.create(
                    **lookup,
                    marks_obtained=float(marks_val),
                    total_marks=total_marks,
                    remarks=r.get("remarks") or "",
                    entered_by=request.user,
                )
                _award_result_points(sp, new_res.percentage)
            saved_count += 1
    return ok(message="Results saved.", count=saved_count)


@api_view(["PATCH"])
@permission_classes([is_role("schooladmin", "teacher"), has_teacher_perm("canEnterMarks")])
def publish_results(request):
    result_ids = request.data.get("resultIds") or []
    publish = bool(request.data.get("publish"))
    if not result_ids:
        return fail("No result IDs provided.", 400)

    qs = Result.objects.filter(id__in=result_ids, school=request.school)
    if publish:
        qs.update(is_published=True, published_at=timezone.now())
    else:
        qs.update(is_published=False, published_at=None)
    return ok(message="Results published." if publish else "Results unpublished.")


@api_view(["GET"])
@permission_classes([is_role("schooladmin", "teacher", "student", "parent")])
def get_report_card(request, student_id=None):
    target_id = student_id or str(request.user.id)
    sp = (
        StudentProfile.objects.select_related("user", "school", "class_teacher__user", "parent__user")
        .filter(user_id=target_id)
        .first()
    )
    if not sp:
        return fail("Student not found.", 404)

    results = list(
        Result.objects.filter(student=sp, exam__isnull=False)
        .select_related("exam")
        .order_by("exam__subject")
    )
    subject_map = {}
    for r in results:
        subj = r.exam.subject
        subject_map.setdefault(subj, []).append(
            {
                "examType": r.exam.exam_type,
                "marks": r.marks_obtained,
                "total": r.total_marks,
                "grade": r.grade,
                "percentage": r.percentage,
            }
        )
    return ok(
        data={
            "student": serialize_student(sp, populate_school=True, populate_relations=True),
            "subjects": subject_map,
            "results": [serialize_result(r) for r in results],
        }
    )
