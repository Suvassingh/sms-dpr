from datetime import datetime, timezone as dt_tz
from django.db.models import F, Q
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView
from apps.accounts.models import StudentProfile
from apps.homework.models import Homework, HomeworkSubmission
from core.permissions import has_teacher_perm, is_role
from core.responses import fail, ok


def _parse_dt(val) -> datetime:
    if isinstance(val, datetime):
        return val
    s = str(val).strip()
    if len(s) == 10:
        return datetime.fromisoformat(s + "T23:59:59+00:00")
    dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=dt_tz.utc)
    return dt


def _serialize_homework(hw: Homework) -> dict:
    ab = None
    if hw.assigned_by:
        tid = getattr(getattr(hw.assigned_by, "teacher_profile", None), "teacher_id", "")
        ab = {"_id": str(hw.assigned_by_id), "name": hw.assigned_by.name, "teacherId": tid}
    subs = [
        {
            "_id": str(s.id),
            "student": str(s.student.user_id),
            "submittedAt": s.submitted_at.isoformat() if s.submitted_at else None,
            "note": s.note,
            "status": s.status,
            "marks": s.marks,
            "feedback": s.feedback,
        }
        for s in hw.submissions.select_related("student").all()
    ]
    return {
        "_id": str(hw.id),
        "id": str(hw.id),
        "school": str(hw.school_id),
        "title": hw.title,
        "description": hw.description,
        "subject": hw.subject,
        "class": hw.class_name,
        "section": hw.section,
        "dueDate": hw.due_date.isoformat(),
        "assignedBy": ab,
        "attachments": hw.attachments or [],
        "submissions": subs,
        "maxMarks": hw.max_marks,
        "isActive": hw.is_active,
        "createdAt": hw.created_at.isoformat() if hw.created_at else None,
    }


class HomeworkListCreateView(APIView):
    def get_permissions(self):
        if self.request.method == "POST":
            return [is_role("schooladmin", "teacher")(), has_teacher_perm("canAssignHomework")()]
        return [IsAuthenticated()]

    def get(self, request):
        qs = (
            Homework.objects.filter(school=request.school, is_active=True)
            .select_related("assigned_by__teacher_profile")
            .prefetch_related("submissions__student")
            .order_by("due_date")
        )
        if request.user.role == "student":
            sp = request.user.student_profile
            qs = qs.filter(class_name=sp.class_name)
            if sp.section:
                qs = qs.filter(section=sp.section)
        elif request.user.role == "teacher":
            assigned = list(request.user.teacher_profile.assigned_classes.all())
            if not assigned:
                return ok(data=[])
            cond = Q()
            for c in assigned:
                cond |= Q(class_name=c.name, section=c.section)
            qs = qs.filter(cond)
        else:
            if request.query_params.get("class"):
                qs = qs.filter(class_name=request.query_params["class"])
            if request.query_params.get("section"):
                qs = qs.filter(section=request.query_params["section"])

        if request.query_params.get("subject"):
            qs = qs.filter(subject=request.query_params["subject"])
        return ok(data=[_serialize_homework(hw) for hw in qs])

    def post(self, request):
        title = (request.data.get("title") or "").strip()
        desc = (request.data.get("description") or "").strip()
        subject = (request.data.get("subject") or "").strip()
        cls = (request.data.get("class") or "").strip()
        due_date = request.data.get("dueDate")
        if not title or not desc or not subject or not cls or not due_date:
            return fail("title, description, subject, class and dueDate are required.", 400)

        if request.user.role == "teacher":
            allowed = any(c.name == cls for c in request.user.teacher_profile.assigned_classes.all())
            if not allowed:
                return fail("You can only assign homework to your assigned classes.", 403)

        hw = Homework.objects.create(
            school=request.school,
            title=title,
            description=desc,
            subject=subject,
            class_name=cls,
            section=request.data.get("section") or "",
            due_date=_parse_dt(due_date),
            max_marks=request.data.get("maxMarks") or None,
            assigned_by=request.user,
        )
        return ok(data=_serialize_homework(hw), message="Homework assigned.", status_code=201)


@api_view(["GET"])
@permission_classes([is_role("student")])
def get_pending_homework(request):
    sp = request.user.student_profile
    qs = (
        Homework.objects.filter(
            school=request.school, class_name=sp.class_name, is_active=True, due_date__gte=timezone.now()
        )
        .exclude(submissions__student=sp)
        .select_related("assigned_by__teacher_profile")
        .prefetch_related("submissions__student")
    )
    items = [_serialize_homework(hw) for hw in qs]
    return ok(data=items, count=len(items))


@api_view(["POST"])
@permission_classes([is_role("student")])
def submit_homework(request, pk):
    hw = Homework.objects.filter(id=pk, school=request.school).first()
    if not hw:
        return fail("Homework not found.", 404)
    sp = request.user.student_profile
    if HomeworkSubmission.objects.filter(homework=hw, student=sp).exists():
        return fail("Already submitted.", 400)

    is_late = timezone.now() > hw.due_date
    HomeworkSubmission.objects.create(
        homework=hw,
        student=sp,
        note=request.data.get("note") or "",
        status="late" if is_late else "submitted",
    )
    StudentProfile.objects.filter(pk=sp.pk).update(points=F("points") + (1 if is_late else 3))
    return ok(message="Submitted (late)." if is_late else "Homework submitted!")


@api_view(["PUT"])
@permission_classes([is_role("schooladmin", "teacher")])
def grade_homework(request, pk):
    hw = Homework.objects.filter(id=pk, school=request.school).first()
    if not hw:
        return fail("Homework not found.", 404)
    student_id = request.data.get("studentId")
    sub = HomeworkSubmission.objects.filter(homework=hw, student__user_id=student_id).first()
    if not sub:
        return fail("Submission not found.", 404)
    sub.marks = request.data.get("marks")
    sub.feedback = request.data.get("feedback") or ""
    sub.status = "graded"
    sub.save(update_fields=["marks", "feedback", "status"])
    return ok(message="Graded.")


@api_view(["DELETE"])
@permission_classes([is_role("schooladmin", "teacher")])
def delete_homework(request, pk):
    qs = Homework.objects.filter(id=pk, school=request.school)
    if request.user.role == "teacher":
        qs = qs.filter(assigned_by=request.user)
    hw = qs.first()
    if not hw:
        return fail("Homework not found or access denied.", 404)
    hw.delete()
    return ok(message="Homework deleted.")
