from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated

from apps.accounts.models import StudentProfile, User
from core.permissions import is_role
from core.responses import fail, ok

from .models import AdmissionEnquiry, VisitorLog


def _ser_visitor(v):
    return {
        "_id": str(v.id),
        "visitorName": v.visitor_name,
        "phone": v.phone,
        "purpose": v.purpose,
        "personToMeet": v.person_to_meet,
        "idCardNo": v.id_card_no,
        "passNumber": v.pass_number,
        "checkIn": v.check_in.isoformat(),
        "checkOut": v.check_out.isoformat() if v.check_out else None,
        "notes": v.notes,
    }


def _ser_enquiry(e):
    return {
        "_id": str(e.id),
        "studentName": e.student_name,
        "parentName": e.parent_name,
        "phone": e.phone,
        "email": e.email,
        "targetGrade": e.target_grade,
        "source": e.source,
        "status": e.status,
        "nextFollowUp": e.next_follow_up.isoformat() if e.next_follow_up else None,
        "notes": e.notes,
        "convertedStudentId": str(e.converted_student_id) if e.converted_student_id else None,
        "createdAt": e.created_at.isoformat(),
    }


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated, is_role("admin", "schooladmin", "school_admin", "platformadmin", "receptionist", "teacher")])
def visitors_view(request):
    if request.method == "GET":
        return ok([_ser_visitor(v) for v in VisitorLog.objects.filter(school=(getattr(request, "school", None) or request.user.school))])
    visitor_name = (request.data.get("visitorName") or "").strip()
    purpose = (request.data.get("purpose") or "").strip()
    if not visitor_name or not purpose:
        return fail("visitorName and purpose are required")
    pass_no = request.data.get("passNumber") or f"VP-{timezone.now().strftime('%H%M%S')}"
    v = VisitorLog.objects.create(
        school=(getattr(request, "school", None) or request.user.school),
        visitor_name=visitor_name,
        phone=request.data.get("phone") or "",
        purpose=purpose,
        person_to_meet=request.data.get("personToMeet") or "",
        id_card_no=request.data.get("idCardNo") or "",
        pass_number=pass_no,
        notes=request.data.get("notes") or "",
    )
    return ok(_ser_visitor(v), status_code=201)


@api_view(["POST"])
@permission_classes([IsAuthenticated, is_role("admin", "schooladmin", "school_admin", "platformadmin", "receptionist", "teacher")])
def visitor_checkout_view(request, pk):
    v = VisitorLog.objects.filter(id=pk, school=(getattr(request, "school", None) or request.user.school)).first()
    if not v:
        return fail("Visitor log not found", 404)
    v.check_out = timezone.now()
    v.save()
    return ok(_ser_visitor(v), message="Visitor checked out")


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated, is_role("admin", "schooladmin", "school_admin", "platformadmin", "receptionist", "teacher")])
def enquiries_view(request):
    if request.method == "GET":
        return ok([_ser_enquiry(e) for e in AdmissionEnquiry.objects.filter(school=(getattr(request, "school", None) or request.user.school))])
    student_name = (request.data.get("studentName") or "").strip()
    phone = (request.data.get("phone") or "").strip()
    if not student_name or not phone:
        return fail("studentName and phone are required")
    e = AdmissionEnquiry.objects.create(
        school=(getattr(request, "school", None) or request.user.school),
        student_name=student_name,
        parent_name=request.data.get("parentName") or "",
        phone=phone,
        email=request.data.get("email") or "",
        target_grade=request.data.get("targetGrade") or "",
        source=request.data.get("source") or "walk-in",
        status=request.data.get("status") or "new",
        next_follow_up=request.data.get("nextFollowUp") or None,
        notes=request.data.get("notes") or "",
    )
    return ok(_ser_enquiry(e), status_code=201)


@api_view(["PATCH", "DELETE"])
@permission_classes([IsAuthenticated, is_role("admin", "schooladmin", "school_admin", "platformadmin", "receptionist")])
def enquiry_detail_view(request, pk):
    e = AdmissionEnquiry.objects.filter(id=pk, school=(getattr(request, "school", None) or request.user.school)).first()
    if not e:
        return fail("Enquiry not found", 404)
    if request.method == "DELETE":
        e.delete()
        return ok(message="Enquiry deleted")
    for field, attr in [
        ("status", "status"),
        ("nextFollowUp", "next_follow_up"),
        ("notes", "notes"),
        ("targetGrade", "target_grade"),
    ]:
        if field in request.data:
            setattr(e, attr, request.data[field] or None if field == "nextFollowUp" else request.data[field])
    e.save()
    return ok(_ser_enquiry(e))


@api_view(["POST"])
@permission_classes([IsAuthenticated, is_role("admin", "schooladmin", "school_admin", "platformadmin", "receptionist")])
def enquiry_convert_view(request, pk):
    e = AdmissionEnquiry.objects.filter(id=pk, school=(getattr(request, "school", None) or request.user.school)).first()
    if not e:
        return fail("Enquiry not found", 404)
    if e.status == "converted" and e.converted_student_id:
        return fail("Enquiry is already converted")

    email = e.email or f"student.{str(e.id)[:8]}@school.local"
    user, created = User.objects.get_or_create(
        email=email,
        defaults={
            "name": e.student_name,
            "role": "student",
            "school": (getattr(request, "school", None) or request.user.school),
            "is_verified": True,
        },
    )
    if created:
        user.set_password("student123")
        user.save()

    student = StudentProfile.objects.create(
        school=(getattr(request, "school", None) or request.user.school),
        user=user,
        student_id=f"ADM-{timezone.now().strftime('%Y%m%d%H%M%S')}",
        class_name=e.target_grade or "",
    )
    e.status = "converted"
    e.converted_student_id = student.id
    e.save()
    return ok(
        {"enquiry": _ser_enquiry(e), "studentId": str(student.id)},
        message=f"Converted {e.student_name} to StudentProfile",
        status_code=201,
    )
