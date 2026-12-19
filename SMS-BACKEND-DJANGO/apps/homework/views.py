import uuid
from datetime import datetime, timezone as dt_tz
from django.conf import settings
from django.core.files.storage import default_storage
from django.db.models import F, Q
from django.utils import timezone
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView
from apps.accounts.models import StudentProfile
from apps.homework.models import Homework, HomeworkSubmission
from core.audit import log_audit
from core.limits import check_storage_limit
from core.permissions import has_teacher_perm, is_role
from core.responses import fail, ok


def _school(request):
    return getattr(request, "school", None) or getattr(request.user, "school", None)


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


def _validate_pdf_upload(uploaded_file) -> tuple[bool, str | None]:
    name = (getattr(uploaded_file, "name", "") or "").strip()
    if not name.lower().endswith(".pdf"):
        return False, "Only PDF files (.pdf) are allowed."
    try:
        head = uploaded_file.read(5)
        uploaded_file.seek(0)
        if not head.startswith(b"%PDF-"):
            return False, "Invalid PDF file. Only genuine PDF documents are allowed."
    except Exception:
        return False, "Could not read uploaded PDF file."
    return True, None


def _serialize_submission(s: HomeworkSubmission) -> dict:
    sp = getattr(s, "student", None)
    user = getattr(sp, "user", None) if sp else None
    return {
        "_id": str(s.id),
        "id": str(s.id),
        "student": str(sp.user_id) if sp else "",
        "studentCode": sp.student_id if sp else "",
        "studentName": user.name if user else "",
        "rollNumber": sp.roll_number if sp else "",
        "submittedAt": s.submitted_at.isoformat() if s.submitted_at else None,
        "note": s.note,
        "fileUrl": s.file_url or (s.file.url if getattr(s, "file", None) and s.file.name else ""),
        "fileName": s.file_name or "",
        "status": s.status,
        "marks": s.marks,
        "feedback": s.feedback,
    }


def _serialize_homework(hw: Homework, viewer=None) -> dict:
    ab = None
    if hw.assigned_by:
        tid = getattr(getattr(hw.assigned_by, "teacher_profile", None), "teacher_id", "")
        ab = {"_id": str(hw.assigned_by_id), "name": hw.assigned_by.name, "teacherId": tid}

    all_subs = list(hw.submissions.select_related("student__user").all())
    submission_count = len(all_subs)
    is_assigned_evaluator = bool(viewer and hw.assigned_by_id and str(viewer.id) == str(hw.assigned_by_id))

    my_submission = None
    if viewer and getattr(viewer, "role", None) == "student":
        visible_subs = [_serialize_submission(s) for s in all_subs if str(s.student.user_id) == str(viewer.id)]
        my_submission = visible_subs[0] if visible_subs else None
    elif is_assigned_evaluator or viewer is None:
        visible_subs = [_serialize_submission(s) for s in all_subs]
    else:
        # Strict LM-03: only the assigned teacher who created the homework sees student submissions & grades
        visible_subs = []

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
        "submissions": visible_subs,
        "submissionCount": submission_count,
        "mySubmission": my_submission,
        "canEvaluate": is_assigned_evaluator,
        "maxMarks": hw.max_marks,
        "isActive": hw.is_active,
        "createdAt": hw.created_at.isoformat() if hw.created_at else None,
    }


class HomeworkListCreateView(APIView):
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_permissions(self):
        if self.request.method == "POST":
            return [is_role("schooladmin", "teacher")(), has_teacher_perm("canAssignHomework")()]
        return [IsAuthenticated()]

    def get(self, request):
        school = _school(request)
        qs = (
            Homework.objects.filter(school=school, is_active=True)
            .select_related("assigned_by__teacher_profile")
            .prefetch_related("submissions__student__user")
            .order_by("due_date")
        )
        if request.user.role == "student":
            sp = getattr(request.user, "student_profile", None)
            if not sp:
                return ok(data=[])
            qs = qs.filter(class_name=sp.class_name)
            if sp.section:
                qs = qs.filter(Q(section="") | Q(section__iexact=sp.section))
        elif request.user.role == "teacher":
            # Only show homework assigned by this teacher (or scoped to their assigned classes)
            qs = qs.filter(assigned_by=request.user)
        else:
            if request.query_params.get("class"):
                qs = qs.filter(class_name=request.query_params["class"])
            if request.query_params.get("section"):
                qs = qs.filter(section=request.query_params["section"])

        if request.query_params.get("subject"):
            qs = qs.filter(subject=request.query_params["subject"])
        return ok(data=[_serialize_homework(hw, viewer=request.user) for hw in qs])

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

        attachments = []
        ref_file = request.FILES.get("file") or request.FILES.get("attachment")
        if ref_file:
            valid_pdf, pdf_err = _validate_pdf_upload(ref_file)
            if not valid_pdf:
                return fail(pdf_err, 400)
            ok_store, store_msg = check_storage_limit(_school(request), int(ref_file.size or 0))
            if not ok_store:
                return fail(store_msg, 403)
            saved_path = default_storage.save(f"homework-attachments/{uuid.uuid4().hex}_{ref_file.name}", ref_file)
            attachments.append(
                {
                    "name": ref_file.name,
                    "url": request.build_absolute_uri(settings.MEDIA_URL + saved_path.lstrip("/")),
                }
            )

        hw = Homework.objects.create(
            school=_school(request),
            title=title,
            description=desc,
            subject=subject,
            class_name=cls,
            section=request.data.get("section") or "",
            due_date=_parse_dt(due_date),
            max_marks=int(request.data["maxMarks"]) if request.data.get("maxMarks") else None,
            attachments=attachments,
            assigned_by=request.user,
        )
        return ok(data=_serialize_homework(hw, viewer=request.user), message="Homework assigned.", status_code=201)


@api_view(["GET"])
@permission_classes([is_role("student")])
def get_pending_homework(request):
    sp = request.user.student_profile
    qs = (
        Homework.objects.filter(
            school=_school(request), class_name=sp.class_name, is_active=True, due_date__gte=timezone.now()
        )
        .exclude(submissions__student=sp)
        .select_related("assigned_by__teacher_profile")
        .prefetch_related("submissions__student__user")
    )
    items = [_serialize_homework(hw, viewer=request.user) for hw in qs]
    return ok(data=items, count=len(items))


@api_view(["POST"])
@permission_classes([is_role("student")])
@parser_classes([MultiPartParser, FormParser, JSONParser])
def submit_homework(request, pk):
    school = _school(request)
    hw = Homework.objects.filter(id=pk, school=school).first()
    if not hw:
        return fail("Homework not found.", 404)
    sp = request.user.student_profile
    if sp.class_name != hw.class_name or (hw.section and sp.section and sp.section != hw.section):
        return fail("You can only submit homework assigned to your class.", 403)

    pdf_file = request.FILES.get("file") or request.FILES.get("pdf")
    require_pdf = str(request.data.get("requirePdf", "")).lower() == "true"
    resubmit = str(request.data.get("resubmit", "")).lower() == "true"

    if require_pdf and not pdf_file:
        return fail("Please upload your homework in PDF format (.pdf).", 400)

    if pdf_file:
        valid_pdf, pdf_err = _validate_pdf_upload(pdf_file)
        if not valid_pdf:
            return fail(pdf_err, 400)
        ok_store, store_msg = check_storage_limit(school, int(pdf_file.size or 0))
        if not ok_store:
            return fail(store_msg, 403)

    is_late = timezone.now() > hw.due_date
    existing = HomeworkSubmission.objects.filter(homework=hw, student=sp).first()
    if existing:
        if not resubmit:
            return fail("Already submitted.", 400)
        if existing.status == "graded":
            return fail("Graded homework cannot be resubmitted.", 400)
        existing.note = request.data.get("note") or existing.note
        existing.status = "late" if is_late else "submitted"
        existing.submitted_at = timezone.now()
        if pdf_file:
            existing.file = pdf_file
            existing.file_name = pdf_file.name
        existing.save()
        if pdf_file and existing.file:
            existing.file_url = request.build_absolute_uri(existing.file.url)
            existing.save(update_fields=["file_url"])
        return ok(
            message="Homework PDF updated!",
            data=_serialize_submission(existing),
        )

    sub = HomeworkSubmission.objects.create(
        homework=hw,
        student=sp,
        note=request.data.get("note") or "",
        status="late" if is_late else "submitted",
        file=pdf_file if pdf_file else None,
        file_name=pdf_file.name if pdf_file else "",
    )
    if sub.file:
        sub.file_url = request.build_absolute_uri(sub.file.url)
        sub.save(update_fields=["file_url"])
    StudentProfile.objects.filter(pk=sp.pk).update(points=F("points") + (1 if is_late else 3))
    log_audit(request, "homework.submitted", "Homework", str(hw.id), {"studentId": sp.student_id, "pdf": sub.file_name})
    return ok(
        message="Submitted (late)." if is_late else "Homework submitted!",
        data=_serialize_submission(sub),
    )


@api_view(["GET"])
@permission_classes([is_role("schooladmin", "teacher")])
def list_homework_submissions(request, pk):
    hw = Homework.objects.filter(id=pk, school=_school(request)).first()
    if not hw:
        return fail("Homework not found.", 404)
    if not hw.assigned_by_id or str(hw.assigned_by_id) != str(request.user.id):
        return fail("Only the assigned teacher who created this homework can view and grade submissions.", 403)
    subs = HomeworkSubmission.objects.filter(homework=hw).select_related("student__user").order_by("-submitted_at")
    return ok(data=[_serialize_submission(s) for s in subs])


@api_view(["PUT"])
@permission_classes([is_role("schooladmin", "teacher")])
def grade_homework(request, pk):
    school = _school(request)
    hw = Homework.objects.filter(id=pk, school=school).first()
    if not hw:
        return fail("Homework not found.", 404)
    if not hw.assigned_by_id or str(hw.assigned_by_id) != str(request.user.id):
        return fail("Only the assigned teacher who created this homework can grade submissions.", 403)

    student_id = request.data.get("studentId")
    sub = HomeworkSubmission.objects.select_related("student__user").filter(homework=hw, student__user_id=student_id).first()
    if not sub:
        return fail("Submission not found.", 404)

    marks_raw = request.data.get("marks")
    if marks_raw is None or marks_raw == "":
        return fail("Marks are required.", 400)
    try:
        marks_val = float(marks_raw)
    except (TypeError, ValueError):
        return fail("Invalid marks value.", 400)
    if marks_val < 0:
        return fail("Marks cannot be negative.", 400)
    if hw.max_marks is not None and marks_val > float(hw.max_marks):
        return fail(f"Marks cannot exceed maximum marks ({hw.max_marks}).", 400)

    sub.marks = marks_val
    sub.feedback = request.data.get("feedback") or ""
    sub.status = "graded"
    sub.save(update_fields=["marks", "feedback", "status"])

    try:
        from apps.communication.views_notifications import dispatch_notification

        dispatch_notification(
            school,
            sub.student.user,
            f"Homework Graded: {hw.title}",
            f"Score: {marks_val}{f'/{hw.max_marks}' if hw.max_marks else ''}. {sub.feedback}".strip(),
            category="homework",
            channel="in_app",
            link="/homework",
        )
    except Exception:
        pass

    log_audit(request, "homework.graded", "HomeworkSubmission", str(sub.id), {"marks": marks_val})
    return ok(message="Graded.", data=_serialize_submission(sub))


@api_view(["DELETE"])
@permission_classes([is_role("schooladmin", "teacher")])
def delete_homework(request, pk):
    qs = Homework.objects.filter(id=pk, school=_school(request))
    if request.user.role == "teacher":
        qs = qs.filter(assigned_by=request.user)
    hw = qs.first()
    if not hw:
        return fail("Homework not found or access denied.", 404)
    hw.delete()
    return ok(message="Homework deleted.")
