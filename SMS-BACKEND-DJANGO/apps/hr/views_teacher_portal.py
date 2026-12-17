from datetime import date
from decimal import Decimal
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated

from apps.accounts.models import SchoolClass, StudentProfile, TeacherProfile
from core.permissions import is_role
from core.responses import fail, ok

from .models import LeaveBalance, LeaveRequest, LeaveType, Payslip, StaffProfile


def _school(request):
    return getattr(request, "school", None) or request.user.school


def _get_or_link_staff(request):
    school = _school(request)
    staff = StaffProfile.objects.filter(school=school, user=request.user).first()
    if not staff and request.user.email:
        staff = StaffProfile.objects.filter(school=school, email=request.user.email).first()
        if staff:
            staff.user = request.user
            staff.save()
    if not staff:
        staff = StaffProfile.objects.create(
            school=school,
            user=request.user,
            employee_code=f"TCH-{str(request.user.id)[:6].upper()}",
            full_name=request.user.name or request.user.email,
            email=request.user.email or "",
            staff_type="teaching",
        )
    return staff


@api_view(["GET"])
@permission_classes([IsAuthenticated, is_role("teacher", "accountant", "receptionist", "admin", "schooladmin", "school_admin")])
def teacher_hr_me_view(request):
    school = _school(request)
    staff = _get_or_link_staff(request)
    year = timezone.now().year
    balances = LeaveBalance.objects.filter(school=school, staff=staff, year=year).select_related("leave_type")
    leaves = LeaveRequest.objects.filter(school=school, staff=staff).select_related("leave_type")
    payslips = Payslip.objects.filter(school=school, staff=staff).select_related("payroll_run")
    leave_types = LeaveType.objects.filter(school=school)

    return ok({
        "staff": {
            "_id": str(staff.id),
            "employeeCode": staff.employee_code,
            "fullName": staff.full_name,
            "email": staff.email,
            "staffType": staff.staff_type,
        },
        "leaveTypes": [{"_id": str(lt.id), "name": lt.name, "annualQuota": lt.annual_quota} for lt in leave_types],
        "balances": [
            {
                "_id": str(b.id),
                "leaveTypeName": b.leave_type.name,
                "totalDays": float(b.total_days),
                "usedDays": float(b.used_days),
                "remaining": float(b.total_days - b.used_days),
            }
            for b in balances
        ],
        "leaves": [
            {
                "_id": str(lr.id),
                "leaveTypeName": lr.leave_type.name,
                "startDate": lr.start_date.isoformat(),
                "endDate": lr.end_date.isoformat(),
                "days": float(lr.days),
                "reason": lr.reason,
                "status": lr.status,
            }
            for lr in leaves
        ],
        "payslips": [
            {
                "_id": str(ps.id),
                "month": ps.payroll_run.month,
                "year": ps.payroll_run.year,
                "basicSalary": float(ps.basic_salary),
                "allowances": float(ps.allowances),
                "deductions": float(ps.deductions),
                "netSalary": float(ps.net_salary),
                "status": ps.status,
            }
            for ps in payslips
        ],
    })


@api_view(["POST"])
@permission_classes([IsAuthenticated, is_role("teacher", "accountant", "receptionist", "admin", "schooladmin", "school_admin")])
def teacher_apply_leave_view(request):
    school = _school(request)
    staff = _get_or_link_staff(request)
    leave_type_id = request.data.get("leaveTypeId")
    start_date = request.data.get("startDate")
    end_date = request.data.get("endDate")
    if not all([leave_type_id, start_date, end_date]):
        return fail("leaveTypeId, startDate, and endDate are required")
    lr = LeaveRequest.objects.create(
        school=school,
        staff=staff,
        leave_type_id=leave_type_id,
        start_date=date.fromisoformat(str(start_date)),
        end_date=date.fromisoformat(str(end_date)),
        days=Decimal(str(request.data.get("days") or 1)),
        reason=request.data.get("reason") or "",
    )
    return ok({"_id": str(lr.id), "status": lr.status}, status_code=201)


@api_view(["GET"])
@permission_classes([IsAuthenticated, is_role("teacher", "accountant", "receptionist", "admin", "schooladmin", "school_admin")])
def teacher_my_classes_view(request):
    school = _school(request)
    tp = TeacherProfile.objects.filter(school=school, user=request.user).first()
    classes = SchoolClass.objects.filter(school=school, class_teacher=tp) if tp else SchoolClass.objects.none()
    result = []
    for c in classes:
        students = StudentProfile.objects.filter(school=school, class_ref=c).select_related("user")
        result.append({
            "_id": str(c.id),
            "name": c.name,
            "section": c.section,
            "studentCount": students.count(),
            "students": [
                {"_id": str(s.id), "studentId": s.student_id, "name": s.user.name if s.user else s.student_id, "rollNumber": s.roll_number}
                for s in students
            ],
        })
    return ok(result)
