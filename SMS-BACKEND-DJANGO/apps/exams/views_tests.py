from datetime import date
from rest_framework.views import APIView
from apps.accounts.models import SchoolClass
from apps.academics.models import Subject
from apps.exams.models import Test
from apps.exams.serializers import serialize_test
from core.permissions import has_teacher_perm, is_role
from core.responses import fail, ok


def _parse_date(val) -> date:
    if isinstance(val, date):
        return val
    return date.fromisoformat(str(val)[:10])


def _teacher_class_ids(user) -> set[str]:
    return {str(c.id) for c in user.teacher_profile.assigned_classes.all()}


class TestListCreateView(APIView):
    def get_permissions(self):
        if self.request.method == "POST":
            return [is_role("schooladmin", "teacher")(), has_teacher_perm("canCreateExam")()]
        return [is_role("schooladmin", "teacher")()]

    def get(self, request):
        qs = Test.objects.filter(school=request.school).select_related("class_ref", "subject").order_by("date")
        if request.user.role == "teacher":
            ids = _teacher_class_ids(request.user)
            if not ids:
                return ok(data=[])
            qs = qs.filter(class_ref_id__in=ids)
        elif request.query_params.get("classId"):
            qs = qs.filter(class_ref_id=request.query_params["classId"])
        if request.query_params.get("subjectId"):
            qs = qs.filter(subject_id=request.query_params["subjectId"])
        return ok(data=[serialize_test(t) for t in qs])

    def post(self, request):
        title = (request.data.get("title") or "").strip()
        class_id = request.data.get("classId")
        subject_id = request.data.get("subjectId")
        raw_date = request.data.get("date")
        total_marks = request.data.get("totalMarks")
        duration = request.data.get("duration")
        if not title or not class_id or not subject_id or not raw_date or not total_marks or not duration:
            return fail("title, classId, subjectId, date, totalMarks and duration are required.", 400)

        if request.user.role == "teacher" and str(class_id) not in _teacher_class_ids(request.user):
            return fail("You can only create tests for your assigned classes.", 403)

        cls = SchoolClass.objects.filter(id=class_id, school=request.school).first()
        subj = Subject.objects.filter(id=subject_id, school=request.school).first()
        if not cls or not subj:
            return fail("Class or subject not found.", 404)

        test = Test.objects.create(
            school=request.school,
            title=title,
            class_ref=cls,
            subject=subj,
            date=_parse_date(raw_date),
            total_marks=int(total_marks),
            duration=int(duration),
            description=request.data.get("description") or "",
        )
        return ok(data=serialize_test(test), message="Test created.", status_code=201)


class TestDetailView(APIView):
    def get_permissions(self):
        if self.request.method in ("PUT", "DELETE"):
            return [is_role("schooladmin", "teacher")(), has_teacher_perm("canCreateExam")()]
        return [is_role("schooladmin", "teacher")()]

    def get(self, request, pk):
        test = Test.objects.select_related("class_ref", "subject").filter(id=pk, school=request.school).first()
        if not test:
            return fail("Test not found.", 404)
        return ok(data=serialize_test(test))

    def put(self, request, pk):
        test = Test.objects.select_related("class_ref", "subject").filter(id=pk, school=request.school).first()
        if not test:
            return fail("Test not found.", 404)
        if request.user.role == "teacher":
            ids = _teacher_class_ids(request.user)
            if str(test.class_ref_id) not in ids:
                return fail("Access denied.", 403)
            new_cls_id = request.data.get("classId")
            if new_cls_id and str(new_cls_id) not in ids:
                return fail("You can only assign tests to your classes.", 403)

        for body_key, field in [("title", "title"), ("description", "description"), ("status", "status")]:
            if body_key in request.data and request.data[body_key] is not None:
                setattr(test, field, request.data[body_key])
        if request.data.get("classId"):
            test.class_ref_id = request.data["classId"]
        if request.data.get("subjectId"):
            test.subject_id = request.data["subjectId"]
        if request.data.get("date"):
            test.date = _parse_date(request.data["date"])
        if request.data.get("totalMarks") is not None:
            test.total_marks = int(request.data["totalMarks"])
        if request.data.get("duration") is not None:
            test.duration = int(request.data["duration"])
        test.save()
        test = Test.objects.select_related("class_ref", "subject").get(pk=test.pk)
        return ok(data=serialize_test(test), message="Test updated.")

    def delete(self, request, pk):
        test = Test.objects.filter(id=pk, school=request.school).first()
        if not test:
            return fail("Test not found.", 404)
        if request.user.role == "teacher" and str(test.class_ref_id) not in _teacher_class_ids(request.user):
            return fail("Access denied.", 403)
        test.delete()
        return ok(message="Test deleted.")
