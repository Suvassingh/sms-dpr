import re
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated

from apps.accounts.models import StudentProfile
from apps.attendance.models import AttendanceEntry, AttendanceRecord, AttendanceSession, StaffAttendance
from apps.hr.models import StaffProfile
from core.permissions import is_role
from core.responses import fail, ok


@api_view(["GET"])
@permission_classes([AllowAny])
def verify_qr_view(request, kind: str, pk):
    if kind == "student":
        s = StudentProfile.objects.filter(id=pk).select_related("user", "school").first()
        if not s:
            return fail("Student not found", 404)
        return ok({
            "kind": "student",
            "id": str(s.id),
            "name": s.user.name if s.user else s.student_id,
            "email": s.user.email if s.user else "",
            "code": s.student_id,
            "className": s.class_name,
            "section": s.section,
            "rollNumber": s.roll_number,
            "gender": s.gender,
            "bloodGroup": s.blood_group,
            "dateOfBirth": s.date_of_birth.isoformat() if s.date_of_birth else "",
            "address": s.address,
            "parentName": s.parent.user.name if s.parent and s.parent.user else "",
            "status": s.status,
            "schoolName": s.school.school_name if s.school else "",
        })
    if kind == "staff":
        st = StaffProfile.objects.filter(id=pk).select_related("school", "department", "designation").first()
        if not st:
            return fail("Staff not found", 404)
        return ok({
            "kind": "staff",
            "id": str(st.id),
            "name": st.full_name,
            "email": st.email,
            "phone": st.phone,
            "code": st.employee_code,
            "staffType": st.staff_type,
            "departmentName": st.department.name if st.department else "",
            "designationName": st.designation.name if st.designation else "",
            "qualification": st.qualification,
            "joiningDate": st.joining_date.isoformat() if st.joining_date else "",
            "status": "active" if st.is_active else "inactive",
            "schoolName": st.school.school_name if st.school else "",
        })
    return fail("Invalid QR type", 400)


@api_view(["POST"])
@permission_classes([IsAuthenticated, is_role("admin", "schooladmin", "school_admin", "platformadmin", "teacher", "receptionist")])
def qr_scan_attendance_view(request):
    raw = (request.data.get("qrValue") or "").strip()
    if not raw:
        return fail("qrValue is required")

    m = re.search(r"(student|staff)/([0-9a-fA-F-]{36})", raw)
    if not m:
        return fail("Invalid QR code format. Expected /verify/student/<id> or /verify/staff/<id>")

    kind, pk = m.group(1), m.group(2)
    today = timezone.localdate()
    school = getattr(request, "school", None) or request.user.school

    if kind == "student":
        if request.user.role not in ("admin", "schooladmin", "school_admin", "platformadmin", "teacher"):
            return fail("Only Admin or Class Teacher can mark student attendance", 403)
        s = StudentProfile.objects.filter(id=pk, school=school).select_related("user").first()
        if not s:
            return fail("Student not found in this school", 404)
        session = AttendanceSession.objects.filter(
            school=school,
            class_name=s.class_name or "General",
            date=today,
        ).first()
        if not session:
            session = AttendanceSession.objects.create(
                school=school,
                class_name=s.class_name or "General",
                section=s.section or "",
                date=today,
                marked_by=request.user,
            )
        AttendanceEntry.objects.update_or_create(
            session=session,
            student=s,
            defaults={"status": "present"},
        )
        AttendanceRecord.objects.update_or_create(
            school=school,
            student=s,
            date=today,
            defaults={"status": "present", "marked_by": request.user},
        )
        return ok({
            "kind": "student",
            "name": s.user.name if s.user else s.student_id,
            "code": s.student_id,
            "className": s.class_name,
            "status": "present",
            "date": today.isoformat(),
        }, message=f"Marked {s.user.name if s.user else s.student_id} present")

    if request.user.role not in ("admin", "schooladmin", "school_admin", "platformadmin"):
        return fail("Only School Admin can mark staff attendance", 403)
    st = StaffProfile.objects.filter(id=pk, school=school).select_related("user").first()
    if not st:
        return fail("Staff not found in this school", 404)
    att_status = request.data.get("status") if request.data.get("status") in ("present", "absent", "late") else "present"
    if st.user:
        StaffAttendance.objects.update_or_create(
            school=school, staff=st.user, date=today, defaults={"status": att_status, "marked_by": request.user}
        )
    return ok({
        "kind": "staff",
        "name": st.full_name,
        "code": st.employee_code,
        "status": att_status,
        "date": today.isoformat(),
    }, message=f"Marked {st.full_name} {att_status}")
