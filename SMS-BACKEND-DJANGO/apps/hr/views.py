from datetime import date
from decimal import Decimal
from django.utils import timezone
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated

from core.limits import check_storage_limit
from core.permissions import is_role
from core.responses import fail, ok

from .models import (
    Department,
    Designation,
    LeaveBalance,
    LeaveRequest,
    LeaveType,
    PayrollRun,
    Payslip,
    SalaryStructure,
    StaffDocument,
    StaffProfile,
)


def _ser_dept(d):
    return {"_id": str(d.id), "name": d.name, "code": d.code, "description": d.description}


def _ser_desig(d):
    return {
        "_id": str(d.id),
        "name": d.name,
        "departmentId": str(d.department_id) if d.department_id else None,
        "departmentName": d.department.name if d.department else "",
    }


def _ser_staff(s):
    today_att = ""
    if s.user_id:
        from apps.attendance.models import StaffAttendance
        rec = StaffAttendance.objects.filter(school=s.school, staff_id=s.user_id, date=timezone.localdate()).first()
        if rec:
            today_att = rec.status
    return {
        "_id": str(s.id),
        "employeeCode": s.employee_code,
        "fullName": s.full_name,
        "email": s.email,
        "phone": s.phone,
        "staffType": s.staff_type,
        "departmentId": str(s.department_id) if s.department_id else None,
        "departmentName": s.department.name if s.department else "",
        "designationId": str(s.designation_id) if s.designation_id else None,
        "designationName": s.designation.name if s.designation else "",
        "joiningDate": s.joining_date.isoformat() if s.joining_date else None,
        "qualification": s.qualification,
        "isActive": s.is_active,
        "todayAttendance": today_att,
    }


def _ser_doc(d):
    return {
        "_id": str(d.id),
        "staffId": str(d.staff_id),
        "staffName": d.staff.full_name,
        "title": d.title,
        "documentType": d.document_type,
        "fileUrl": d.file_url,
        "notes": d.notes,
        "createdAt": d.created_at.isoformat(),
    }


def _ser_leave_type(lt):
    return {
        "_id": str(lt.id),
        "name": lt.name,
        "annualQuota": lt.annual_quota,
        "isPaid": lt.is_paid,
    }


def _ser_leave(lr):
    return {
        "_id": str(lr.id),
        "staffId": str(lr.staff_id),
        "staffName": lr.staff.full_name,
        "leaveTypeId": str(lr.leave_type_id),
        "leaveTypeName": lr.leave_type.name,
        "startDate": lr.start_date.isoformat(),
        "endDate": lr.end_date.isoformat(),
        "days": float(lr.days),
        "reason": lr.reason,
        "status": lr.status,
        "reviewNote": lr.review_note,
        "createdAt": lr.created_at.isoformat(),
    }


def _ser_salary(ss):
    return {
        "_id": str(ss.id),
        "staffId": str(ss.staff_id),
        "staffName": ss.staff.full_name,
        "employeeCode": ss.staff.employee_code,
        "basicSalary": float(ss.basic_salary),
        "allowances": float(ss.allowances),
        "deductions": float(ss.deductions),
        "netSalary": float(ss.net_salary),
        "bankName": ss.bank_name,
        "bankAccount": ss.bank_account,
    }


def _ser_payroll(pr):
    return {
        "_id": str(pr.id),
        "month": pr.month,
        "year": pr.year,
        "status": pr.status,
        "totalNet": float(pr.total_net),
        "payslipCount": pr.payslips.count(),
        "createdAt": pr.created_at.isoformat(),
    }


def _ser_payslip(ps):
    return {
        "_id": str(ps.id),
        "payrollRunId": str(ps.payroll_run_id),
        "month": ps.payroll_run.month,
        "year": ps.payroll_run.year,
        "staffId": str(ps.staff_id),
        "staffName": ps.staff.full_name,
        "employeeCode": ps.staff.employee_code,
        "basicSalary": float(ps.basic_salary),
        "allowances": float(ps.allowances),
        "deductions": float(ps.deductions),
        "netSalary": float(ps.net_salary),
        "status": ps.status,
    }


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated, is_role("admin", "schooladmin", "school_admin", "platformadmin", "accountant", "teacher")])
def departments_view(request):
    if request.method == "GET":
        items = Department.objects.filter(school=(getattr(request, "school", None) or request.user.school))
        return ok([_ser_dept(d) for d in items])
    if request.user.role not in ("admin", "schooladmin", "school_admin", "platformadmin"):
        return fail("Only admin can manage departments", 403)
    name = (request.data.get("name") or "").strip()
    if not name:
        return fail("Department name is required")
    dept, created = Department.objects.get_or_create(
        school=(getattr(request, "school", None) or request.user.school),
        name=name,
        defaults={
            "code": (request.data.get("code") or "").strip(),
            "description": request.data.get("description") or "",
        },
    )
    return ok(_ser_dept(dept), status_code=201 if created else 200)


@api_view(["DELETE"])
@permission_classes([IsAuthenticated, is_role("admin", "schooladmin", "school_admin", "platformadmin", "accountant")])
def department_detail_view(request, pk):
    dept = Department.objects.filter(id=pk, school=(getattr(request, "school", None) or request.user.school)).first()
    if not dept:
        return fail("Department not found", 404)
    dept.delete()
    return ok(message="Department deleted")


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated, is_role("admin", "schooladmin", "school_admin", "platformadmin", "accountant", "teacher")])
def designations_view(request):
    if request.method == "GET":
        items = Designation.objects.filter(school=(getattr(request, "school", None) or request.user.school)).select_related("department")
        return ok([_ser_desig(d) for d in items])
    if request.user.role not in ("admin", "schooladmin", "school_admin", "platformadmin"):
        return fail("Only admin can manage designations", 403)
    name = (request.data.get("name") or "").strip()
    if not name:
        return fail("Designation name is required")
    dept_id = request.data.get("departmentId") or None
    desig, created = Designation.objects.get_or_create(
        school=(getattr(request, "school", None) or request.user.school),
        name=name,
        defaults={"department_id": dept_id},
    )
    return ok(_ser_desig(desig), status_code=201 if created else 200)


@api_view(["DELETE"])
@permission_classes([IsAuthenticated, is_role("admin", "schooladmin", "school_admin", "platformadmin", "accountant")])
def designation_detail_view(request, pk):
    desig = Designation.objects.filter(id=pk, school=(getattr(request, "school", None) or request.user.school)).first()
    if not desig:
        return fail("Designation not found", 404)
    desig.delete()
    return ok(message="Designation deleted")


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated, is_role("admin", "schooladmin", "school_admin", "platformadmin", "accountant", "teacher")])
def staff_list_view(request):
    if request.method == "GET":
        qs = StaffProfile.objects.filter(school=(getattr(request, "school", None) or request.user.school)).select_related("department", "designation")
        search = (request.query_params.get("search") or "").strip()
        staff_type = (request.query_params.get("staffType") or "").strip()
        sort = (request.query_params.get("sort") or "name_asc").strip()
        if search:
            from django.db.models import Q
            qs = qs.filter(Q(full_name__icontains=search) | Q(employee_code__icontains=search) | Q(email__icontains=search))
        if staff_type and staff_type != "all":
            qs = qs.filter(staff_type=staff_type)
        if sort == "name_desc":
            qs = qs.order_by("-full_name")
        elif sort == "code_asc":
            qs = qs.order_by("employee_code")
        else:
            qs = qs.order_by("full_name")
        return ok([_ser_staff(s) for s in qs])
    if request.user.role not in ("admin", "schooladmin", "school_admin", "platformadmin"):
        return fail("Only admin can add staff", 403)
    full_name = (request.data.get("fullName") or "").strip()
    employee_code = (request.data.get("employeeCode") or "").strip()
    if not full_name or not employee_code:
        return fail("fullName and employeeCode are required")
    if StaffProfile.objects.filter(school=(getattr(request, "school", None) or request.user.school), employee_code=employee_code).exists():
        return fail("Employee code already exists")
    staff = StaffProfile.objects.create(
        school=(getattr(request, "school", None) or request.user.school),
        employee_code=employee_code,
        full_name=full_name,
        email=request.data.get("email") or "",
        phone=request.data.get("phone") or "",
        staff_type=request.data.get("staffType") or "teaching",
        department_id=request.data.get("departmentId") or None,
        designation_id=request.data.get("designationId") or None,
        joining_date=request.data.get("joiningDate") or None,
        qualification=request.data.get("qualification") or "",
    )
    return ok(_ser_staff(staff), status_code=201)


@api_view(["PATCH", "DELETE"])
@permission_classes([IsAuthenticated, is_role("admin", "schooladmin", "school_admin", "platformadmin", "accountant")])
def staff_detail_view(request, pk):
    staff = StaffProfile.objects.filter(id=pk, school=(getattr(request, "school", None) or request.user.school)).first()
    if not staff:
        return fail("Staff not found", 404)
    if request.method == "DELETE":
        staff.delete()
        return ok(message="Staff deleted")
    for field, attr in [
        ("fullName", "full_name"),
        ("email", "email"),
        ("phone", "phone"),
        ("staffType", "staff_type"),
        ("departmentId", "department_id"),
        ("designationId", "designation_id"),
        ("qualification", "qualification"),
        ("isActive", "is_active"),
    ]:
        if field in request.data:
            setattr(staff, attr, request.data[field])
    staff.save()
    return ok(_ser_staff(staff))


@api_view(["GET", "POST"])
@parser_classes([MultiPartParser, FormParser, JSONParser])
@permission_classes([IsAuthenticated, is_role("admin", "schooladmin", "school_admin", "platformadmin", "accountant", "teacher")])
def staff_documents_view(request):
    school = getattr(request, "school", None) or request.user.school
    if request.method == "GET":
        qs = StaffDocument.objects.filter(school=school).select_related("staff")
        staff_id = request.query_params.get("staffId")
        if staff_id:
            qs = qs.filter(staff_id=staff_id)
        return ok([_ser_doc(d) for d in qs])
    staff_id = request.data.get("staffId")
    title = (request.data.get("title") or "").strip()
    if not staff_id or not title:
        return fail("staffId and title are required")
    uploaded_file = request.FILES.get("file")
    if uploaded_file:
        allowed_storage, storage_msg = check_storage_limit(school, int(uploaded_file.size or 0))
        if not allowed_storage:
            return fail(storage_msg, 403)
    doc = StaffDocument.objects.create(
        school=school,
        staff_id=staff_id,
        title=title,
        document_type=request.data.get("documentType") or "certificate",
        file=uploaded_file,
        file_url=request.data.get("fileUrl") or "",
        notes=request.data.get("notes") or "",
    )
    if uploaded_file and doc.file:
        doc.file_url = request.build_absolute_uri(doc.file.url)
        doc.save(update_fields=["file_url"])
    return ok(_ser_doc(doc), status_code=201)


@api_view(["DELETE"])
@permission_classes([IsAuthenticated, is_role("admin", "schooladmin", "school_admin", "platformadmin", "accountant")])
def staff_document_detail_view(request, pk):
    doc = StaffDocument.objects.filter(id=pk, school=(getattr(request, "school", None) or request.user.school)).first()
    if not doc:
        return fail("Document not found", 404)
    if doc.file:
        doc.file.delete(save=False)
    doc.delete()
    return ok(message="Document deleted")


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated, is_role("admin", "schooladmin", "school_admin", "platformadmin", "accountant", "teacher")])
def leave_types_view(request):
    if request.method == "GET":
        return ok([_ser_leave_type(lt) for lt in LeaveType.objects.filter(school=(getattr(request, "school", None) or request.user.school))])
    if request.user.role not in ("admin", "schooladmin", "school_admin", "platformadmin"):
        return fail("Only admin can manage leave types", 403)
    name = (request.data.get("name") or "").strip()
    if not name:
        return fail("Leave type name is required")
    lt, created = LeaveType.objects.get_or_create(
        school=(getattr(request, "school", None) or request.user.school),
        name=name,
        defaults={
            "annual_quota": int(request.data.get("annualQuota") or 12),
            "is_paid": bool(request.data.get("isPaid", True)),
        },
    )
    return ok(_ser_leave_type(lt), status_code=201 if created else 200)


@api_view(["DELETE"])
@permission_classes([IsAuthenticated, is_role("admin", "schooladmin", "school_admin", "platformadmin", "accountant")])
def leave_type_detail_view(request, pk):
    lt = LeaveType.objects.filter(id=pk, school=(getattr(request, "school", None) or request.user.school)).first()
    if not lt:
        return fail("Leave type not found", 404)
    lt.delete()
    return ok(message="Leave type deleted")


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated, is_role("admin", "schooladmin", "school_admin", "platformadmin", "accountant", "teacher")])
def leave_requests_view(request):
    if request.method == "GET":
        qs = LeaveRequest.objects.filter(school=(getattr(request, "school", None) or request.user.school)).select_related("staff", "leave_type")
        return ok([_ser_leave(lr) for lr in qs])
    staff_id = request.data.get("staffId")
    leave_type_id = request.data.get("leaveTypeId")
    start_date = request.data.get("startDate")
    end_date = request.data.get("endDate")
    if not all([staff_id, leave_type_id, start_date, end_date]):
        return fail("staffId, leaveTypeId, startDate, and endDate are required")
    lr = LeaveRequest.objects.create(
        school=(getattr(request, "school", None) or request.user.school),
        staff_id=staff_id,
        leave_type_id=leave_type_id,
        start_date=date.fromisoformat(str(start_date)),
        end_date=date.fromisoformat(str(end_date)),
        days=Decimal(str(request.data.get("days") or 1)),
        reason=request.data.get("reason") or "",
    )
    return ok(_ser_leave(lr), status_code=201)


@api_view(["POST"])
@permission_classes([IsAuthenticated, is_role("admin", "schooladmin", "school_admin", "platformadmin", "accountant")])
def leave_approve_view(request, pk):
    lr = LeaveRequest.objects.filter(id=pk, school=(getattr(request, "school", None) or request.user.school)).select_related("staff", "leave_type").first()
    if not lr:
        return fail("Leave request not found", 404)
    lr.status = "approved"
    lr.reviewed_by = request.user
    lr.review_note = request.data.get("reviewNote") or ""
    lr.save()

    year = lr.start_date.year
    bal, _ = LeaveBalance.objects.get_or_create(
        school=(getattr(request, "school", None) or request.user.school),
        staff=lr.staff,
        leave_type=lr.leave_type,
        year=year,
        defaults={"total_days": lr.leave_type.annual_quota, "used_days": 0},
    )
    bal.used_days = bal.used_days + lr.days
    bal.save()
    return ok(_ser_leave(lr), message="Leave approved")


@api_view(["POST"])
@permission_classes([IsAuthenticated, is_role("admin", "schooladmin", "school_admin", "platformadmin", "accountant")])
def leave_reject_view(request, pk):
    lr = LeaveRequest.objects.filter(id=pk, school=(getattr(request, "school", None) or request.user.school)).select_related("staff", "leave_type").first()
    if not lr:
        return fail("Leave request not found", 404)
    lr.status = "rejected"
    lr.reviewed_by = request.user
    lr.review_note = request.data.get("reviewNote") or ""
    lr.save()
    return ok(_ser_leave(lr), message="Leave rejected")


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated, is_role("admin", "schooladmin", "school_admin", "platformadmin", "accountant")])
def salary_structures_view(request):
    if request.method == "GET":
        qs = SalaryStructure.objects.filter(school=(getattr(request, "school", None) or request.user.school)).select_related("staff")
        return ok([_ser_salary(s) for s in qs])
    staff_id = request.data.get("staffId")
    if not staff_id:
        return fail("staffId is required")
    ss, _ = SalaryStructure.objects.update_or_create(
        school=(getattr(request, "school", None) or request.user.school),
        staff_id=staff_id,
        defaults={
            "basic_salary": Decimal(str(request.data.get("basicSalary") or 0)),
            "allowances": Decimal(str(request.data.get("allowances") or 0)),
            "deductions": Decimal(str(request.data.get("deductions") or 0)),
            "bank_name": request.data.get("bankName") or "",
            "bank_account": request.data.get("bankAccount") or "",
        },
    )
    return ok(_ser_salary(ss), status_code=201)


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated, is_role("admin", "schooladmin", "school_admin", "platformadmin", "accountant")])
def payroll_runs_view(request):
    if request.method == "GET":
        qs = PayrollRun.objects.filter(school=(getattr(request, "school", None) or request.user.school))
        return ok([_ser_payroll(pr) for pr in qs])
    now = timezone.now()
    month = int(request.data.get("month") or now.month)
    year = int(request.data.get("year") or now.year)
    if PayrollRun.objects.filter(school=(getattr(request, "school", None) or request.user.school), month=month, year=year).exists():
        return fail(f"Payroll for {month}/{year} already exists")
    run = PayrollRun.objects.create(
        school=(getattr(request, "school", None) or request.user.school),
        month=month,
        year=year,
        status="finalized",
        processed_by=request.user,
    )
    structures = SalaryStructure.objects.filter(school=(getattr(request, "school", None) or request.user.school), staff__is_active=True).select_related("staff")
    total_net = Decimal("0.00")
    for ss in structures:
        net = ss.net_salary
        Payslip.objects.create(
            school=(getattr(request, "school", None) or request.user.school),
            payroll_run=run,
            staff=ss.staff,
            basic_salary=ss.basic_salary,
            allowances=ss.allowances,
            deductions=ss.deductions,
            net_salary=net,
            status="generated",
        )
        total_net += net
    run.total_net = total_net
    run.save()
    return ok(_ser_payroll(run), status_code=201)


@api_view(["POST"])
@permission_classes([IsAuthenticated, is_role("admin", "schooladmin", "school_admin", "platformadmin", "accountant")])
def payroll_mark_paid_view(request, pk):
    run = PayrollRun.objects.filter(id=pk, school=(getattr(request, "school", None) or request.user.school)).first()
    if not run:
        return fail("Payroll run not found", 404)
    run.status = "paid"
    run.save()
    run.payslips.update(status="paid")
    return ok(_ser_payroll(run), message="Payroll marked as paid")


@api_view(["GET"])
@permission_classes([IsAuthenticated, is_role("admin", "schooladmin", "school_admin", "platformadmin", "accountant", "teacher")])
def payslips_view(request):
    qs = Payslip.objects.filter(school=(getattr(request, "school", None) or request.user.school)).select_related("payroll_run", "staff")
    run_id = request.query_params.get("payrollRunId")
    if run_id:
        qs = qs.filter(payroll_run_id=run_id)
    return ok([_ser_payslip(ps) for ps in qs])
