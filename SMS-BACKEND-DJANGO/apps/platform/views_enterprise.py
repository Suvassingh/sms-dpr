import csv
import hashlib
import io
import json
import zipfile
from datetime import timedelta
from django.db import transaction
from django.db.models import Count
from django.http import HttpResponse
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated

from apps.accounts.models import AuditLog, SchoolClass, StudentProfile, TeacherProfile, User
from apps.attendance.models import AttendanceEntry
from apps.exams.models import Result
from apps.fees.models import Concession, Expense, FeePayment, IncomeRecord
from apps.hr.models import StaffProfile
from apps.library.models import Book
from core.audit import log_audit
from core.backup import build_tenant_backup_dict, restore_tenant_from_dict
from core.branch_access import filter_queryset_by_branch, get_enforced_branch_id
from core.permissions import is_role
from core.responses import fail, ok

from .models_enterprise import Branch, TenantAPIKey

ADMIN_ROLES = ("admin", "schooladmin", "school_admin", "platformadmin")

AVAILABLE_API_SCOPES = [
    "students:read",
    "teachers:read",
    "classes:read",
    "attendance:read",
    "attendance:write",
    "fees:read",
    "branches:read",
    "*",
]

SUPPORTED_INTEGRATIONS = [
    {
        "id": "biometric-attendance",
        "name": "Biometric & RFID Attendance",
        "method": "POST",
        "endpoint": "/api/integrations/v1/attendance/biometric",
        "scope": "attendance:write",
        "description": "Push student punch-in records from biometric or RFID turnstiles.",
    },
    {
        "id": "sis-students",
        "name": "SIS Student Directory Sync",
        "method": "GET",
        "endpoint": "/api/integrations/v1/students",
        "scope": "students:read",
        "description": "Read active student rosters filtered by class, section, or branch.",
    },
    {
        "id": "sis-teachers",
        "name": "Faculty & HR Sync",
        "method": "GET",
        "endpoint": "/api/integrations/v1/teachers",
        "scope": "teachers:read",
        "description": "Sync teacher profiles, subjects, and branch assignments.",
    },
    {
        "id": "sis-classes",
        "name": "Classes & Sections Sync",
        "method": "GET",
        "endpoint": "/api/integrations/v1/classes",
        "scope": "classes:read",
        "description": "Retrieve class rooms, sections, and timetable subjects.",
    },
    {
        "id": "erp-fees",
        "name": "Accounting / ERP Fee Ledger",
        "method": "GET",
        "endpoint": "/api/integrations/v1/fees",
        "scope": "fees:read",
        "description": "Export fee billing summary and collected receipts to external accounting.",
    },
    {
        "id": "campus-branches",
        "name": "Multi-Branch Directory",
        "method": "GET",
        "endpoint": "/api/integrations/v1/branches",
        "scope": "branches:read",
        "description": "List campus branch codes, addresses, and status.",
    },
]


def _school(request):
    return getattr(request, "school", None) or request.user.school


def _serialize_branch(b: Branch, counts: dict | None = None) -> dict:
    c = counts or {}
    return {
        "_id": str(b.id),
        "id": str(b.id),
        "name": b.name,
        "code": b.code,
        "address": b.address,
        "phone": b.phone,
        "email": b.email,
        "principalName": b.principal_name,
        "isMain": b.is_main,
        "isActive": b.is_active,
        "userCount": c.get("users", 0),
        "studentCount": c.get("students", 0),
        "teacherCount": c.get("teachers", 0),
        "classCount": c.get("classes", 0),
        "createdAt": b.created_at.isoformat() if b.created_at else None,
    }


def _branch_counts_map(school) -> dict[str, dict]:
    counts: dict[str, dict] = {}
    for row in User.objects.filter(school=school, branch__isnull=False).values("branch_id").annotate(total=Count("id")):
        counts.setdefault(str(row["branch_id"]), {})["users"] = row["total"]
    for row in StudentProfile.objects.filter(school=school, branch__isnull=False).values("branch_id").annotate(total=Count("id")):
        counts.setdefault(str(row["branch_id"]), {})["students"] = row["total"]
    for row in TeacherProfile.objects.filter(school=school, branch__isnull=False).values("branch_id").annotate(total=Count("id")):
        counts.setdefault(str(row["branch_id"]), {})["teachers"] = row["total"]
    for row in SchoolClass.objects.filter(school=school, branch__isnull=False).values("branch_id").annotate(total=Count("id")):
        counts.setdefault(str(row["branch_id"]), {})["classes"] = row["total"]
    return counts


def _serialize_api_key(k: TenantAPIKey) -> dict:
    return {
        "_id": str(k.id),
        "id": str(k.id),
        "name": k.name,
        "keyPrefix": k.key_prefix,
        "scopes": list(k.scopes) if k.scopes else ["*"],
        "expiresAt": k.expires_at.isoformat() if k.expires_at else None,
        "isExpired": bool(k.expires_at and k.expires_at <= timezone.now()),
        "allowedIps": k.allowed_ips or "",
        "branchId": str(k.branch_id) if k.branch_id else None,
        "branchName": k.branch.name if (k.branch_id and k.branch) else "",
        "requestCount": k.request_count,
        "lastUsedAt": k.last_used_at.isoformat() if k.last_used_at else None,
        "createdByName": k.created_by.name if (k.created_by_id and k.created_by) else "",
        "isActive": k.is_active,
        "createdAt": k.created_at.isoformat() if k.created_at else None,
    }


def _next_branch_code(school) -> str:
    n = Branch.objects.filter(school=school).count() + 1
    while Branch.objects.filter(school=school, code=f"BR-{n:02d}").exists():
        n += 1
    return f"BR-{n:02d}"


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def branches_view(request):
    school = _school(request)
    if request.method == "GET":
        items = Branch.objects.filter(school=school)
        enforced = get_enforced_branch_id(request)
        if enforced:
            items = items.filter(id=enforced)
        counts = _branch_counts_map(school)
        return ok([_serialize_branch(b, counts.get(str(b.id))) for b in items])

    if not is_role(*ADMIN_ROLES)().has_permission(request, None):
        return fail("Only school admins can create branches.", 403)

    name = (request.data.get("name") or "").strip()
    if not name:
        return fail("Branch name is required.", 400)
    if Branch.objects.filter(school=school, name__iexact=name).exists():
        return fail(f"Branch '{name}' already exists.", 400)

    has_any = Branch.objects.filter(school=school).exists()
    want_main = bool(request.data.get("isMain", False)) or not has_any
    code = (request.data.get("code") or "").strip().upper() or _next_branch_code(school)

    with transaction.atomic():
        if want_main:
            Branch.objects.filter(school=school, is_main=True).update(is_main=False)
        b = Branch.objects.create(
            school=school,
            name=name,
            code=code,
            address=(request.data.get("address") or "").strip(),
            phone=(request.data.get("phone") or "").strip(),
            email=(request.data.get("email") or "").strip().lower(),
            principal_name=(request.data.get("principalName") or "").strip(),
            is_main=want_main,
            is_active=bool(request.data.get("isActive", True)),
        )
    log_audit(request, "branch.created", "Branch", str(b.id), {"name": b.name, "code": b.code, "isMain": b.is_main})
    return ok(_serialize_branch(b), message="Branch created.", status_code=201)


@api_view(["GET", "PUT", "PATCH", "DELETE"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES)])
def branch_detail_view(request, pk):
    school = _school(request)
    b = Branch.objects.filter(id=pk, school=school).first()
    if not b:
        return fail("Branch not found.", 404)

    if request.method == "GET":
        counts = _branch_counts_map(school)
        return ok(_serialize_branch(b, counts.get(str(b.id))))

    if request.method in ("PUT", "PATCH"):
        if "name" in request.data:
            new_name = (request.data.get("name") or "").strip()
            if not new_name:
                return fail("Branch name cannot be empty.", 400)
            if Branch.objects.filter(school=school, name__iexact=new_name).exclude(id=b.id).exists():
                return fail(f"Branch '{new_name}' already exists.", 400)
            b.name = new_name

        for body_key, field in [
            ("code", "code"),
            ("address", "address"),
            ("phone", "phone"),
            ("email", "email"),
            ("principalName", "principal_name"),
        ]:
            if body_key in request.data and request.data[body_key] is not None:
                val = str(request.data[body_key]).strip()
                if field == "code":
                    val = val.upper()
                elif field == "email":
                    val = val.lower()
                setattr(b, field, val)

        if "isActive" in request.data:
            b.is_active = bool(request.data["isActive"])

        want_main = request.data.get("isMain")
        with transaction.atomic():
            if want_main is True:
                Branch.objects.filter(school=school, is_main=True).exclude(id=b.id).update(is_main=False)
                b.is_main = True
            elif want_main is False and b.is_main:
                other = Branch.objects.filter(school=school).exclude(id=b.id).first()
                if other:
                    b.is_main = False
            b.save()

        counts = _branch_counts_map(school)
        log_audit(request, "branch.updated", "Branch", str(b.id), {"name": b.name, "code": b.code, "isMain": b.is_main})
        return ok(_serialize_branch(b, counts.get(str(b.id))), message="Branch updated.")

    was_main = b.is_main
    name = b.name
    b.delete()
    if was_main:
        fallback = Branch.objects.filter(school=school, is_active=True).first() or Branch.objects.filter(school=school).first()
        if fallback:
            fallback.is_main = True
            fallback.save(update_fields=["is_main"])
    log_audit(request, "branch.deleted", "Branch", str(pk), {"name": name})
    return ok(message="Branch deleted.")


def _parse_api_expiry(data: dict):
    expires_at_raw = data.get("expiresAt")
    expires_in_days = data.get("expiresInDays")
    if expires_at_raw:
        dt = parse_datetime(str(expires_at_raw))
        if dt is None:
            raise ValueError("Invalid expiresAt timestamp.")
        if timezone.is_naive(dt):
            dt = timezone.make_aware(dt)
        return dt
    if expires_in_days is not None and str(expires_in_days).strip() != "":
        days = int(expires_in_days)
        if days <= 0:
            raise ValueError("expiresInDays must be positive.")
        return timezone.now() + timedelta(days=days)
    return None


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES)])
def api_keys_view(request):
    school = _school(request)
    if request.method == "GET":
        keys = TenantAPIKey.objects.filter(school=school).select_related("branch", "created_by").order_by("-created_at")
        return ok(
            [_serialize_api_key(k) for k in keys],
            availableScopes=AVAILABLE_API_SCOPES,
            supportedIntegrations=SUPPORTED_INTEGRATIONS,
        )

    name = (request.data.get("name") or "").strip()
    if not name:
        return fail("API key name is required.", 400)

    raw_scopes = request.data.get("scopes")
    if raw_scopes is None or (isinstance(raw_scopes, list) and len(raw_scopes) == 0):
        scopes = ["*"]
    elif isinstance(raw_scopes, list):
        invalid = [s for s in raw_scopes if s not in AVAILABLE_API_SCOPES]
        if invalid:
            return fail(f"Invalid scope(s): {', '.join(invalid)}", 400)
        scopes = list(dict.fromkeys(raw_scopes))
    else:
        return fail("scopes must be a list of scope strings.", 400)

    try:
        expires_at = _parse_api_expiry(request.data)
    except Exception as exc:
        return fail(str(exc), 400)

    branch = None
    branch_id = request.data.get("branchId")
    if branch_id and str(branch_id).lower() not in ("all", "none", "null"):
        branch = Branch.objects.filter(id=branch_id, school=school).first()
        if not branch:
            return fail("Selected branch not found in your school.", 400)

    allowed_ips = (request.data.get("allowedIps") or "").strip()

    raw, prefix = TenantAPIKey.generate_key()
    key_hash = hashlib.sha256(raw.encode()).hexdigest()
    k = TenantAPIKey.objects.create(
        school=school,
        name=name,
        key_prefix=prefix,
        key_hash=key_hash,
        scopes=scopes,
        expires_at=expires_at,
        allowed_ips=allowed_ips,
        branch=branch,
        created_by=request.user,
    )
    log_audit(request, "apikey.created", "TenantAPIKey", str(k.id), {"name": k.name, "scopes": scopes})
    payload = _serialize_api_key(k)
    payload["rawKey"] = raw
    return ok(payload, message="API key generated.", status_code=201)


@api_view(["PATCH", "PUT", "DELETE"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES)])
def api_key_detail_view(request, pk):
    school = _school(request)
    k = TenantAPIKey.objects.filter(id=pk, school=school).select_related("branch", "created_by").first()
    if not k:
        return fail("API key not found.", 404)

    if request.method == "DELETE":
        name = k.name
        k.delete()
        log_audit(request, "apikey.revoked", "TenantAPIKey", str(pk), {"name": name})
        return ok(message="API key revoked.")

    if "name" in request.data and (request.data.get("name") or "").strip():
        k.name = request.data["name"].strip()
    if "isActive" in request.data:
        k.is_active = bool(request.data["isActive"])
    if "allowedIps" in request.data and request.data["allowedIps"] is not None:
        k.allowed_ips = str(request.data["allowedIps"]).strip()
    if "scopes" in request.data and isinstance(request.data["scopes"], list):
        invalid = [s for s in request.data["scopes"] if s not in AVAILABLE_API_SCOPES]
        if invalid:
            return fail(f"Invalid scope(s): {', '.join(invalid)}", 400)
        k.scopes = list(dict.fromkeys(request.data["scopes"])) or ["*"]
    if "branchId" in request.data:
        bid = request.data.get("branchId")
        if not bid or str(bid).lower() in ("all", "none", "null"):
            k.branch = None
        else:
            branch = Branch.objects.filter(id=bid, school=school).first()
            if not branch:
                return fail("Selected branch not found.", 400)
            k.branch = branch
    if "expiresAt" in request.data or "expiresInDays" in request.data:
        try:
            k.expires_at = _parse_api_expiry(request.data)
        except Exception as exc:
            return fail(str(exc), 400)

    k.save()
    log_audit(request, "apikey.updated", "TenantAPIKey", str(k.id), {"name": k.name, "isActive": k.is_active})
    return ok(_serialize_api_key(k), message="API key updated.")


@api_view(["POST"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES)])
def api_key_rotate_view(request, pk):
    school = _school(request)
    k = TenantAPIKey.objects.filter(id=pk, school=school).select_related("branch", "created_by").first()
    if not k:
        return fail("API key not found.", 404)

    raw, prefix = TenantAPIKey.generate_key()
    k.key_prefix = prefix
    k.key_hash = hashlib.sha256(raw.encode()).hexdigest()
    k.is_active = True
    k.save(update_fields=["key_prefix", "key_hash", "is_active"])
    log_audit(request, "apikey.rotated", "TenantAPIKey", str(k.id), {"name": k.name, "keyPrefix": prefix})
    payload = _serialize_api_key(k)
    payload["rawKey"] = raw
    return ok(payload, message="API key rotated. Copy the new secret key now.")


@api_view(["GET"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES)])
def alumni_list_view(request):
    school = _school(request)
    alumni = StudentProfile.objects.filter(school=school, status__in=["graduated", "alumni", "inactive"]).select_related("user")
    return ok([
        {
            "_id": str(s.id),
            "studentId": s.student_id,
            "name": s.user.name if s.user else "",
            "email": s.user.email if s.user else "",
            "className": s.class_name,
            "status": s.status,
        }
        for s in alumni
    ])


def _rows_to_csv_str(headers: list[str], rows: list[list]) -> str:
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(headers)
    writer.writerows(rows)
    return out.getvalue()


@api_view(["GET"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES)])
def export_data_zip_view(request):
    school = _school(request)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("school_snapshot.json", json.dumps(build_tenant_backup_dict(school), default=str, indent=2))

        stu_qs = list(StudentProfile.objects.filter(school=school).select_related("user", "category"))
        students_json = [
            {
                "id": str(s.id),
                "studentId": s.student_id,
                "name": s.user.name if s.user else "",
                "email": s.user.email if s.user else "",
                "phone": s.user.phone if s.user else "",
                "class": s.class_name,
                "section": s.section,
                "rollNumber": s.roll_number,
                "category": s.category.name if s.category else "",
                "status": s.status,
            }
            for s in stu_qs
        ]
        zf.writestr("students.json", json.dumps(students_json, default=str, indent=2))
        zf.writestr(
            "students.csv",
            _rows_to_csv_str(
                ["Student ID", "Name", "Email", "Phone", "Class", "Section", "Roll No", "Category", "Status"],
                [[x["studentId"], x["name"], x["email"], x["phone"], x["class"], x["section"], x["rollNumber"], x["category"], x["status"]] for x in students_json],
            ),
        )

        teachers_json = [
            {
                "teacherId": t.teacher_id,
                "name": t.user.name if t.user else "",
                "email": t.user.email if t.user else "",
                "phone": t.user.phone if t.user else "",
                "qualification": t.qualification,
            }
            for t in TeacherProfile.objects.filter(school=school).select_related("user")
        ]
        zf.writestr("teachers.json", json.dumps(teachers_json, default=str, indent=2))

        staff = list(StaffProfile.objects.filter(school=school).values("id", "employee_code", "full_name", "email", "phone", "staff_type"))
        zf.writestr("staff.json", json.dumps(staff, default=str, indent=2))

        classes = list(SchoolClass.objects.filter(school=school).values("id", "name", "section", "room", "subjects"))
        zf.writestr("classes.json", json.dumps(classes, default=str, indent=2))

        fee_qs = list(FeePayment.objects.filter(school=school).select_related("student__user"))
        fees_json = [
            {
                "title": f.title,
                "student": f.student.user.name if (f.student and f.student.user) else "",
                "studentId": f.student.student_id if f.student else "",
                "grossAmount": float(f.gross_amount or f.amount),
                "discountAmount": float(f.discount_amount or 0),
                "netAmount": float(f.amount),
                "paidAmount": float(f.paid_amount),
                "status": f.status,
                "receiptNo": f.receipt_no or "",
                "dueDate": f.due_date.isoformat() if f.due_date else "",
            }
            for f in fee_qs
        ]
        zf.writestr("fees.json", json.dumps(fees_json, default=str, indent=2))
        zf.writestr(
            "fees.csv",
            _rows_to_csv_str(
                ["Student ID", "Student", "Fee Title", "Gross", "Discount", "Net", "Paid", "Status", "Receipt No", "Due Date"],
                [[x["studentId"], x["student"], x["title"], x["grossAmount"], x["discountAmount"], x["netAmount"], x["paidAmount"], x["status"], x["receiptNo"], x["dueDate"]] for x in fees_json],
            ),
        )

        concessions = list(Concession.objects.filter(school=school).values("type", "value", "is_pct", "referral_code", "description"))
        zf.writestr("concessions.json", json.dumps(concessions, default=str, indent=2))

        expenses = list(Expense.objects.filter(school=school).values("title", "category_name", "vendor", "amount", "expense_date", "payment_mode"))
        zf.writestr("expenses.json", json.dumps(expenses, default=str, indent=2))

        income = list(IncomeRecord.objects.filter(school=school).values("title", "category_name", "source", "amount", "income_date", "payment_mode"))
        zf.writestr("income.json", json.dumps(income, default=str, indent=2))

        books = list(Book.objects.filter(school=school).values("title", "author", "isbn", "category", "total_copies", "available_copies"))
        zf.writestr("library_books.json", json.dumps(books, default=str, indent=2))

        audits = list(AuditLog.objects.filter(school=school)[:500].values("actor_name", "actor_role", "action", "entity_type", "entity_id", "created_at"))
        zf.writestr("audit_logs.json", json.dumps(audits, default=str, indent=2))

    log_audit(request, "tenant.data_exported", "School", str(school.id))
    buf.seek(0)
    resp = HttpResponse(buf.getvalue(), content_type="application/zip")
    resp["Content-Disposition"] = f'attachment; filename="school_export_{school.school_code}.zip"'
    return resp


@api_view(["GET"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES)])
def tenant_backup_download_view(request):
    school = _school(request)
    payload = build_tenant_backup_dict(school)
    log_audit(request, "tenant.backup_created", "School", str(school.id))
    stamp = timezone.localdate().isoformat()
    resp = HttpResponse(json.dumps(payload, indent=2, default=str), content_type="application/json")
    resp["Content-Disposition"] = f'attachment; filename="tenant_backup_{school.school_code}_{stamp}.json"'
    return resp


@api_view(["POST"])
@parser_classes([MultiPartParser, FormParser, JSONParser])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES)])
def tenant_backup_restore_view(request):
    school = _school(request)
    uploaded = request.FILES.get("file")
    try:
        if uploaded:
            payload = json.loads(uploaded.read().decode("utf-8"))
        elif isinstance(request.data.get("backup"), dict):
            payload = request.data["backup"]
        else:
            payload = dict(request.data)
        summary = restore_tenant_from_dict(payload, target_school=school)
    except Exception as exc:
        return fail(f"Backup restore failed: {exc}", 400)

    log_audit(request, "tenant.backup_restored", "School", str(school.id), summary.get("restored"))
    return ok(data=summary, message="Tenant backup restored successfully.")


@api_view(["GET"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES, "teacher", "accountant")])
def export_report_xlsx_view(request):
    school = _school(request)
    report_type = (request.query_params.get("type") or "students").strip().lower()

    if report_type == "staff":
        rows = [["Employee Code", "Full Name", "Email", "Phone", "Type", "Qualification", "Status"]]
        for s in StaffProfile.objects.filter(school=school):
            rows.append([s.employee_code, s.full_name, s.email, s.phone, s.staff_type, s.qualification, "Active" if s.is_active else "Inactive"])
    elif report_type == "attendance":
        rows = [["Date", "Class", "Section", "Student ID", "Student Name", "Status", "Remark"]]
        entries = (
            AttendanceEntry.objects.filter(session__school=school)
            .select_related("session", "student__user")
            .order_by("-session__date")[:1000]
        )
        for e in entries:
            rows.append([
                e.session.date.isoformat(),
                e.session.class_name,
                e.session.section,
                e.student.student_id if e.student else "",
                e.student.user.name if (e.student and e.student.user) else "",
                e.status,
                e.remark,
            ])
    elif report_type == "exams":
        rows = [["Exam", "Class", "Subject", "Student ID", "Student Name", "Obtained", "Max Marks", "Percentage", "Grade"]]
        results = (
            Result.objects.filter(school=school)
            .select_related("exam", "student__user")
            .order_by("-created_at")[:1000]
        )
        for r in results:
            max_m = float(getattr(r, "total_marks", 0) or getattr(r.exam, "total_marks", 100) or 100)
            obt = float(getattr(r, "marks_obtained", 0) or 0)
            pct = round((obt / max_m) * 100, 1) if max_m > 0 else 0
            rows.append([
                r.exam.title if r.exam else "",
                getattr(r.exam, "class_name", ""),
                getattr(r, "subject", "") or getattr(r.exam, "subject", ""),
                r.student.student_id if r.student else "",
                r.student.user.name if (r.student and r.student.user) else "",
                obt,
                max_m,
                f"{pct}%",
                getattr(r, "grade", ""),
            ])
    elif report_type == "finance":
        rows = [["Student ID", "Student Name", "Class", "Fee Title", "Gross", "Discount", "Net Payable", "Paid", "Balance", "Status", "Receipt No", "Due Date"]]
        for f in FeePayment.objects.filter(school=school).select_related("student__user").order_by("-created_at")[:1000]:
            net = float(f.amount)
            paid = float(f.paid_amount)
            rows.append([
                f.student.student_id if f.student else "",
                f.student.user.name if (f.student and f.student.user) else "",
                f.student.class_name if f.student else "",
                f.title,
                float(f.gross_amount or f.amount),
                float(f.discount_amount or 0),
                net,
                paid,
                max(0.0, net - paid),
                f.status,
                f.receipt_no or "",
                f.due_date.isoformat() if f.due_date else "",
            ])
    elif report_type == "overview":
        rows = [
            ["Metric", "Value"],
            ["School Name", school.school_name],
            ["School Code", school.school_code],
            ["Total Students", StudentProfile.objects.filter(school=school).count()],
            ["Total Teachers", TeacherProfile.objects.filter(school=school).count()],
            ["Total Staff", StaffProfile.objects.filter(school=school).count()],
            ["Total Classes", SchoolClass.objects.filter(school=school).count()],
            ["Library Books", Book.objects.filter(school=school).count()],
            ["Fee Records", FeePayment.objects.filter(school=school).count()],
        ]
    else:
        rows = [["Student ID", "Name", "Class", "Section", "Roll No", "Category", "Status"]]
        for s in StudentProfile.objects.filter(school=school).select_related("user", "category"):
            rows.append([
                s.student_id,
                s.user.name if s.user else "",
                s.class_name,
                s.section,
                s.roll_number,
                s.category.name if s.category else "",
                s.status,
            ])

    try:
        import openpyxl

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = report_type.capitalize()[:31]
        for r in rows:
            ws.append(r)
        out = io.BytesIO()
        wb.save(out)
        out.seek(0)
        resp = HttpResponse(
            out.getvalue(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        resp["Content-Disposition"] = f'attachment; filename="{report_type}_report.xlsx"'
        return resp
    except ImportError:
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerows(rows)
        resp = HttpResponse(out.getvalue(), content_type="text/csv")
        resp["Content-Disposition"] = f'attachment; filename="{report_type}_report.csv"'
        return resp


def swagger_docs_view(request):
    html = """<!DOCTYPE html>
<html>
<head>
  <title>SMS API Docs</title>
  <link rel="stylesheet" href="https://unpkg.com/swagger-ui-dist@5/swagger-ui.css" />
</head>
<body>
  <div id="swagger-ui"></div>
  <script src="https://unpkg.com/swagger-ui-dist@5/swagger-ui-bundle.js"></script>
  <script>
    SwaggerUIBundle({ url: '/api/schema/', dom_id: '#swagger-ui' });
  </script>
</body>
</html>"""
    return HttpResponse(html, content_type="text/html")
