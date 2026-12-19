from datetime import date
from django.db import transaction
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated

from apps.accounts.models import SchoolClass, StudentProfile, TeacherProfile
from apps.attendance.models import AttendanceEntry, AttendanceRecord, AttendanceSession
from apps.fees.models import FeePayment
from apps.platform.models_enterprise import Branch
from core.audit import log_audit
from core.branch_access import can_access_record_branch, filter_queryset_by_branch, get_enforced_branch_id
from core.responses import fail, ok


def _check_scope(request, required_scope: str) -> tuple[bool, str | None]:
    api_key = getattr(request, "api_key", None)
    if api_key is not None:
        scopes = list(getattr(request, "api_scopes", []) or [])
        if "*" in scopes or required_scope in scopes:
            return True, None
        return False, f"API key lacks required scope '{required_scope}'."
    if request.user.role in ("schooladmin", "platformadmin"):
        return True, None
    return False, "Admin or valid Tenant API Key required."


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def integration_ping_view(request):
    api_key = getattr(request, "api_key", None)
    if api_key is None and request.user.role not in ("schooladmin", "platformadmin"):
        return fail("Admin or valid Tenant API Key required.", 403)
    school = request.school
    return ok(
        data={
            "status": "ok",
            "authMode": "api_key" if api_key else "jwt",
            "apiKeyName": api_key.name if api_key else None,
            "scopes": list(getattr(request, "api_scopes", ["*"]) if api_key else ["*"]),
            "enforcedBranchId": get_enforced_branch_id(request),
            "school": {
                "id": str(school.id),
                "schoolName": school.school_name,
                "schoolCode": school.school_code,
            },
            "serverTime": timezone.now().isoformat(),
        }
    )


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def integration_branches_view(request):
    allowed, msg = _check_scope(request, "branches:read")
    if not allowed:
        return fail(msg, 403)
    qs = Branch.objects.filter(school=request.school, is_active=True)
    enforced = get_enforced_branch_id(request)
    if enforced:
        qs = qs.filter(id=enforced)
    data = [
        {
            "id": str(b.id),
            "name": b.name,
            "code": b.code,
            "address": b.address,
            "phone": b.phone,
            "email": b.email,
            "isMain": b.is_main,
        }
        for b in qs
    ]
    return ok(data=data, count=len(data))


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def integration_students_view(request):
    allowed, msg = _check_scope(request, "students:read")
    if not allowed:
        return fail(msg, 403)
    qs = StudentProfile.objects.filter(school=request.school, user__is_active=True).select_related("user", "branch")
    qs = filter_queryset_by_branch(qs, request, "branch_id")
    if request.query_params.get("class"):
        qs = qs.filter(class_name=request.query_params["class"])
    if request.query_params.get("section"):
        qs = qs.filter(section__iexact=request.query_params["section"])
    limit = min(500, max(1, int(request.query_params.get("limit") or 100)))
    rows = [
        {
            "id": str(s.user_id),
            "studentId": s.student_id,
            "name": s.user.name,
            "class": s.class_name,
            "section": s.section,
            "rollNumber": s.roll_number,
            "email": s.user.email or "",
            "phone": s.user.phone or "",
            "branchId": str(s.branch_id) if s.branch_id else None,
            "branchName": s.branch.name if (s.branch_id and s.branch) else "",
            "status": s.status,
        }
        for s in qs.order_by("class_name", "roll_number")[:limit]
    ]
    return ok(data=rows, count=len(rows))


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def integration_teachers_view(request):
    allowed, msg = _check_scope(request, "teachers:read")
    if not allowed:
        return fail(msg, 403)
    qs = TeacherProfile.objects.filter(school=request.school, user__is_active=True).select_related("user", "branch")
    qs = filter_queryset_by_branch(qs, request, "branch_id")
    rows = [
        {
            "id": str(t.user_id),
            "teacherId": t.teacher_id,
            "name": t.user.name,
            "email": t.user.email or "",
            "phone": t.user.phone or "",
            "designation": t.designation,
            "subjects": t.subjects or [],
            "classes": t.classes or [],
            "branchId": str(t.branch_id) if t.branch_id else None,
            "branchName": t.branch.name if (t.branch_id and t.branch) else "",
        }
        for t in qs
    ]
    return ok(data=rows, count=len(rows))


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def integration_classes_view(request):
    allowed, msg = _check_scope(request, "classes:read")
    if not allowed:
        return fail(msg, 403)
    qs = SchoolClass.objects.filter(school=request.school).select_related("branch")
    qs = filter_queryset_by_branch(qs, request, "branch_id")
    rows = [
        {
            "id": str(c.id),
            "name": c.name,
            "section": c.section,
            "room": c.room,
            "subjects": c.subjects or [],
            "branchId": str(c.branch_id) if c.branch_id else None,
            "branchName": c.branch.name if (c.branch_id and c.branch) else "",
        }
        for c in qs.order_by("name", "section")
    ]
    return ok(data=rows, count=len(rows))


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def integration_attendance_view(request):
    allowed, msg = _check_scope(request, "attendance:read")
    if not allowed:
        return fail(msg, 403)
    qs = AttendanceEntry.objects.filter(session__school=request.school).select_related(
        "session", "student__user", "student__branch"
    )
    qs = filter_queryset_by_branch(qs, request, "student__branch_id")
    if request.query_params.get("date"):
        try:
            d = date.fromisoformat(str(request.query_params["date"])[:10])
            qs = qs.filter(session__date=d)
        except Exception:
            pass
    if request.query_params.get("class"):
        qs = qs.filter(session__class_name=request.query_params["class"])
    rows = [
        {
            "id": str(r.id),
            "date": r.session.date.isoformat(),
            "class": r.session.class_name,
            "section": r.session.section,
            "studentId": r.student.student_id,
            "studentName": r.student.user.name,
            "status": r.status,
            "remark": r.remark,
            "branchName": r.student.branch.name if (r.student.branch_id and r.student.branch) else "",
        }
        for r in qs.order_by("-session__date", "student__roll_number")[:200]
    ]
    return ok(data=rows, count=len(rows))


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def integration_biometric_attendance_view(request):
    allowed, msg = _check_scope(request, "attendance:write")
    if not allowed:
        return fail(msg, 403)

    items = request.data.get("records")
    if not isinstance(items, list):
        items = [request.data]

    processed = 0
    errors = []
    with transaction.atomic():
        for idx, item in enumerate(items):
            sid = (item.get("studentId") or "").strip()
            status_val = (item.get("status") or "present").strip().lower()
            if status_val not in ("present", "absent", "late"):
                status_val = "present"
            raw_date = item.get("date")
            try:
                att_date = date.fromisoformat(str(raw_date)[:10]) if raw_date else timezone.localdate()
            except Exception:
                errors.append(f"Row {idx + 1}: invalid date")
                continue

            sp = (
                StudentProfile.objects.select_related("user", "class_ref")
                .filter(school=request.school, student_id__iexact=sid)
                .first()
            )
            if not sp:
                errors.append(f"Row {idx + 1}: student '{sid}' not found")
                continue
            if not can_access_record_branch(request, sp.branch_id):
                errors.append(f"Row {idx + 1}: student '{sid}' belongs to another branch")
                continue

            session, _ = AttendanceSession.objects.get_or_create(
                school=request.school,
                class_name=sp.class_name or "10",
                section=sp.section or "A",
                date=att_date,
                defaults={"marked_by": request.user, "subject": ""},
            )
            AttendanceEntry.objects.update_or_create(
                session=session,
                student=sp,
                defaults={
                    "status": status_val,
                    "remark": (item.get("remark") or "Biometric Punch").strip(),
                },
            )
            cls_ref = sp.class_ref or SchoolClass.objects.filter(
                school=request.school, name=sp.class_name or "10", section=(sp.section or "A").upper()
            ).first()
            if cls_ref:
                AttendanceRecord.objects.update_or_create(
                    school=request.school,
                    student=sp,
                    date=att_date,
                    defaults={
                        "class_ref": cls_ref,
                        "status": status_val,
                        "marked_by_id": request.user.id,
                        "marked_by_role": request.user.role,
                        "marked_by_name": request.user.name,
                    },
                )
            processed += 1

    if processed == 0 and errors:
        return fail("; ".join(errors), 400)

    log_audit(request, "integration.biometric_attendance", "AttendanceSession", "", {"processed": processed})
    return ok(
        data={"processed": processed, "errors": errors},
        message=f"Recorded {processed} biometric attendance punch(es).",
        status_code=201,
    )


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def integration_fees_view(request):
    allowed, msg = _check_scope(request, "fees:read")
    if not allowed:
        return fail(msg, 403)
    qs = FeePayment.objects.filter(school=request.school).select_related("student__user", "student__branch")
    qs = filter_queryset_by_branch(qs, request, "student__branch_id")
    if request.query_params.get("status"):
        qs = qs.filter(status=request.query_params["status"])
    records = list(qs.order_by("-created_at")[:200])
    total_billed = sum(float(f.amount or 0) for f in records)
    total_collected = sum(float(f.paid_amount or 0) for f in records)
    rows = [
        {
            "id": str(f.id),
            "studentId": f.student.student_id if f.student else "",
            "studentName": f.student.user.name if (f.student and f.student.user) else "",
            "title": f.title,
            "amount": float(f.amount or 0),
            "paidAmount": float(f.paid_amount or 0),
            "status": f.status,
            "receiptNo": f.receipt_no or "",
            "dueDate": f.due_date.isoformat() if f.due_date else None,
            "branchName": f.student.branch.name if (f.student and f.student.branch_id and f.student.branch) else "",
        }
        for f in records
    ]
    return ok(
        data={
            "summary": {
                "totalBilled": total_billed,
                "totalCollected": total_collected,
                "totalPending": max(0.0, total_billed - total_collected),
                "count": len(rows),
            },
            "payments": rows,
        }
    )
