from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated

from apps.accounts.models import StudentProfile
from apps.hostel.models import RoomAllocation
from apps.library.models import BookIssue
from apps.transport.models import BusRoute, BusTrip
from core.permissions import is_role
from core.responses import fail, ok


def _school(request):
    return getattr(request, "school", None) or request.user.school


@api_view(["GET"])
@permission_classes([IsAuthenticated, is_role("student")])
def student_portal_summary_view(request):
    school = _school(request)
    student = StudentProfile.objects.filter(school=school, user=request.user).select_related("user", "school").first()
    if not student:
        return fail("Student profile not found", 404)

    routes = BusRoute.objects.filter(school=school, students=student)
    trips = BusTrip.objects.filter(school=school, route__in=routes).select_related("route", "vehicle", "driver")[:5]
    hostel_alloc = RoomAllocation.objects.filter(school=school, student=student, is_active=True).select_related("room", "room__hostel").first()
    library_issues = BookIssue.objects.filter(school=school, issued_to=student.id).select_related("book").order_by("-issue_date")[:20]

    return ok({
        "idCard": {
            "id": str(student.id),
            "name": student.user.name if student.user else student.student_id,
            "studentId": student.student_id,
            "className": student.class_name,
            "section": student.section,
            "rollNumber": student.roll_number,
            "bloodGroup": student.blood_group,
            "schoolName": student.school.school_name if student.school else "",
        },
        "transport": {
            "routes": [{"_id": str(r.id), "routeName": r.route_name, "routeNumber": r.route_number} for r in routes],
            "trips": [
                {
                    "_id": str(t.id),
                    "routeName": t.route.route_name,
                    "vehiclePlate": t.vehicle.plate_number if t.vehicle else "",
                    "status": t.status,
                    "currentStop": t.current_stop,
                }
                for t in trips
            ],
        },
        "hostel": {
            "hostelName": hostel_alloc.room.hostel.name,
            "roomNumber": hostel_alloc.room.room_number,
            "bedNumber": hostel_alloc.bed_number,
            "monthlyFee": float(hostel_alloc.room.monthly_fee),
        } if hostel_alloc else None,
        "library": [
            {
                "_id": str(i.id),
                "bookTitle": i.book.title if i.book else "",
                "status": i.status,
                "dueDate": i.due_date.isoformat() if i.due_date else None,
            }
            for i in library_issues
        ],
    })
