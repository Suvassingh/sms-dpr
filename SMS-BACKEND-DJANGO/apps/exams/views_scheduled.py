from datetime import date
from django.db import transaction
from rest_framework.decorators import api_view, permission_classes
from rest_framework.views import APIView
from apps.accounts.models import SchoolClass
from apps.exams.models import ExamSubject, ScheduledExam
from apps.exams.serializers import serialize_exam_subject, serialize_scheduled_exam
from core.permissions import has_teacher_perm, is_role
from core.responses import fail, ok


def _parse_date(val) -> date:
    if isinstance(val, date):
        return val
    return date.fromisoformat(str(val)[:10])


def _teacher_class_ids(user) -> set[str]:
    return {str(c.id) for c in user.teacher_profile.assigned_classes.all()}


class ScheduledExamListCreateView(APIView):
    def get_permissions(self):
        if self.request.method == "POST":
            return [is_role("schooladmin", "teacher")(), has_teacher_perm("canCreateExam")()]
        return [is_role("schooladmin", "teacher")()]

    def get(self, request):
        qs = ScheduledExam.objects.filter(school=request.school).select_related("class_ref").order_by("start_date")
        if request.user.role == "teacher":
            ids = _teacher_class_ids(request.user)
            if not ids:
                return ok(data=[])
            qs = qs.filter(class_ref_id__in=ids)
        elif request.query_params.get("classId"):
            qs = qs.filter(class_ref_id=request.query_params["classId"])
        return ok(data=[serialize_scheduled_exam(e) for e in qs])

    def post(self, request):
        title = (request.data.get("title") or "").strip()
        class_id = request.data.get("classId")
        exam_type = request.data.get("examType")
        start_date = request.data.get("startDate")
        end_date = request.data.get("endDate")
        subjects = request.data.get("subjects")
        if not title or not class_id or not exam_type or not start_date or not end_date:
            return fail("title, classId, examType, startDate and endDate are required.", 400)
        if not isinstance(subjects, list) or len(subjects) == 0:
            return fail("At least one subject with date, totalMarks and duration is required.", 400)

        if request.user.role == "teacher" and str(class_id) not in _teacher_class_ids(request.user):
            return fail("You can only create exams for your assigned classes.", 403)

        cls = SchoolClass.objects.filter(id=class_id, school=request.school).first()
        if not cls:
            return fail("Class not found.", 404)

        with transaction.atomic():
            se = ScheduledExam.objects.create(
                school=request.school,
                title=title,
                class_ref=cls,
                exam_type=exam_type,
                start_date=_parse_date(start_date),
                end_date=_parse_date(end_date),
                description=request.data.get("description") or "",
            )
            ExamSubject.objects.bulk_create(
                [
                    ExamSubject(
                        school=request.school,
                        exam=se,
                        subject_id=s["subjectId"],
                        date=_parse_date(s["date"]),
                        total_marks=int(s["totalMarks"]),
                        duration=int(s["duration"]),
                    )
                    for s in subjects
                ]
            )
        return ok(data=serialize_scheduled_exam(se), message="Exam created.", status_code=201)


class ScheduledExamDetailView(APIView):
    def get_permissions(self):
        if self.request.method in ("PUT", "DELETE"):
            return [is_role("schooladmin", "teacher")(), has_teacher_perm("canCreateExam")()]
        return [is_role("schooladmin", "teacher")()]

    def get(self, request, pk):
        se = ScheduledExam.objects.select_related("class_ref").filter(id=pk, school=request.school).first()
        if not se:
            return fail("Exam not found.", 404)
        subjects = ExamSubject.objects.filter(exam=se).select_related("subject").order_by("date")
        return ok(data=serialize_scheduled_exam(se, subjects=subjects))

    def put(self, request, pk):
        se = ScheduledExam.objects.select_related("class_ref").filter(id=pk, school=request.school).first()
        if not se:
            return fail("Exam not found.", 404)
        if request.user.role == "teacher":
            ids = _teacher_class_ids(request.user)
            if str(se.class_ref_id) not in ids:
                return fail("Access denied.", 403)
            if request.data.get("classId") and str(request.data["classId"]) not in ids:
                return fail("You can only assign exams to your classes.", 403)

        with transaction.atomic():
            for body_key, field in [
                ("title", "title"),
                ("examType", "exam_type"),
                ("description", "description"),
                ("status", "status"),
            ]:
                if body_key in request.data and request.data[body_key] is not None:
                    setattr(se, field, request.data[body_key])
            if request.data.get("classId"):
                se.class_ref_id = request.data["classId"]
            if request.data.get("startDate"):
                se.start_date = _parse_date(request.data["startDate"])
            if request.data.get("endDate"):
                se.end_date = _parse_date(request.data["endDate"])
            se.save()

            subjects = request.data.get("subjects")
            if isinstance(subjects, list):
                ExamSubject.objects.filter(exam=se).delete()
                if subjects:
                    ExamSubject.objects.bulk_create(
                        [
                            ExamSubject(
                                school=request.school,
                                exam=se,
                                subject_id=s["subjectId"],
                                date=_parse_date(s["date"]),
                                total_marks=int(s["totalMarks"]),
                                duration=int(s["duration"]),
                            )
                            for s in subjects
                        ]
                    )
        se = ScheduledExam.objects.select_related("class_ref").get(pk=se.pk)
        return ok(data=serialize_scheduled_exam(se), message="Exam updated.")

    def delete(self, request, pk):
        se = ScheduledExam.objects.filter(id=pk, school=request.school).first()
        if not se:
            return fail("Exam not found.", 404)
        if request.user.role == "teacher" and str(se.class_ref_id) not in _teacher_class_ids(request.user):
            return fail("Access denied.", 403)
        se.delete()
        return ok(message="Exam deleted.")


@api_view(["GET"])
@permission_classes([is_role("schooladmin", "teacher")])
def get_exam_subjects(request, pk):
    subjects = ExamSubject.objects.filter(exam_id=pk, school=request.school).select_related("subject").order_by("date")
    return ok(data=[serialize_exam_subject(es) for es in subjects])
