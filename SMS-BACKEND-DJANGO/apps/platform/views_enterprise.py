import csv
import hashlib
import io
import json
import zipfile
from django.http import HttpResponse
from django.utils import timezone
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated

from apps.accounts.models import AuditLog, SchoolClass, StudentProfile, TeacherProfile
from apps.attendance.models import AttendanceEntry
from apps.exams.models import Result
from apps.fees.models import Concession, Expense, FeePayment, IncomeRecord
from apps.hr.models import StaffProfile
from apps.library.models import Book
from core.audit import log_audit
from core.backup import build_tenant_backup_dict, restore_tenant_from_dict
from core.permissions import is_role
from core.responses import fail, ok

from .models_enterprise import Branch, TenantAPIKey

ADMIN_ROLES = ("admin", "schooladmin", "school_admin", "platformadmin")


def _school(request):
    return getattr(request, "school", None) or request.user.school


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES)])
def branches_view(request):
    school = _school(request)
    if request.method == "GET":
        items = Branch.objects.filter(school=school)
        return ok([
            {"_id": str(b.id), "name": b.name, "code": b.code, "address": b.address, "phone": b.phone, "isMain": b.is_main}
            for b in items
        ])
    name = (request.data.get("name") or "").strip()
    if not name:
        return fail("Branch name is required")
    b, created = Branch.objects.get_or_create(
        school=school,
        name=name,
        defaults={
            "code": request.data.get("code") or "",
            "address": request.data.get("address") or "",
            "phone": request.data.get("phone") or "",
            "is_main": bool(request.data.get("isMain", False)),
        },
    )
    return ok(
        {"_id": str(b.id), "name": b.name, "code": b.code, "address": b.address, "phone": b.phone, "isMain": b.is_main},
        status_code=201 if created else 200,
    )


@api_view(["DELETE"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES)])
def branch_detail_view(request, pk):
    b = Branch.objects.filter(id=pk, school=_school(request)).first()
    if not b:
        return fail("Branch not found", 404)
    b.delete()
    return ok(message="Branch deleted")


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES)])
def api_keys_view(request):
    school = _school(request)
    if request.method == "GET":
        keys = TenantAPIKey.objects.filter(school=school)
        return ok([
            {"_id": str(k.id), "name": k.name, "keyPrefix": k.key_prefix, "isActive": k.is_active, "createdAt": k.created_at.isoformat()}
            for k in keys
        ])
    name = (request.data.get("name") or "").strip()
    if not name:
        return fail("API key name is required")
    raw, prefix = TenantAPIKey.generate_key()
    key_hash = hashlib.sha256(raw.encode()).hexdigest()
    k = TenantAPIKey.objects.create(school=school, name=name, key_prefix=prefix, key_hash=key_hash)
    return ok(
        {"_id": str(k.id), "name": k.name, "keyPrefix": k.key_prefix, "rawKey": raw, "isActive": k.is_active},
        status_code=201,
    )


@api_view(["DELETE"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES)])
def api_key_detail_view(request, pk):
    k = TenantAPIKey.objects.filter(id=pk, school=_school(request)).first()
    if not k:
        return fail("API key not found", 404)
    k.delete()
    return ok(message="API key revoked")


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
