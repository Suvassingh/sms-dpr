from django.db.models import Q
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated

from apps.accounts.models import StudentProfile
from apps.homework.models import Homework
from apps.homework.views import _serialize_homework
from apps.hostel.models import RoomAllocation
from apps.library.models import BookIssue
from apps.transport.models import BusRoute, BusTrip, TransportAssignment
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

    routes = list(BusRoute.objects.filter(school=school, students=student).prefetch_related("stops"))
    active_assign = (
        TransportAssignment.objects.filter(school=school, student=student, is_active=True)
        .select_related("route", "vehicle")
        .first()
    )
    if active_assign and all(r.id != active_assign.route_id for r in routes):
        routes.append(active_assign.route)

    trips = BusTrip.objects.filter(school=school, route__in=routes).select_related("route", "vehicle", "driver")[:5]
    hostel_alloc = (
        RoomAllocation.objects.filter(school=school, student=student, is_active=True)
        .select_related("room", "room__hostel")
        .first()
    )
    library_issues = (
        BookIssue.objects.filter(school=school)
        .filter(Q(issued_to=request.user) | Q(issued_to_id=student.id))
        .select_related("book")
        .order_by("-issue_date")[:20]
    )

    hw_qs = (
        Homework.objects.filter(school=school, is_active=True, class_name=student.class_name)
        .select_related("assigned_by__teacher_profile")
        .prefetch_related("submissions__student__user")
        .order_by("due_date")
    )
    if student.section:
        hw_qs = hw_qs.filter(Q(section="") | Q(section__iexact=student.section))

    homework_items = [_serialize_homework(hw, viewer=request.user) for hw in hw_qs]
    hw_graded = sum(1 for h in homework_items if (h.get("mySubmission") or {}).get("status") == "graded")
    hw_submitted = sum(
        1 for h in homework_items if h.get("mySubmission") and (h.get("mySubmission") or {}).get("status") != "graded"
    )
    hw_pending = max(0, len(homework_items) - hw_graded - hw_submitted)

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
        "homework": homework_items,
        "homeworkSummary": {
            "total": len(homework_items),
            "pending": hw_pending,
            "submitted": hw_submitted,
            "graded": hw_graded,
        },
        "transport": {
            "assignment": {
                "routeName": active_assign.route.route_name,
                "routeNumber": active_assign.route.route_number,
                "vehiclePlate": active_assign.vehicle.plate_number if active_assign.vehicle else active_assign.route.vehicle_no,
                "pickupStop": active_assign.pickup_stop,
                "dropStop": active_assign.drop_stop,
                "monthlyFee": float(active_assign.monthly_fee),
            } if active_assign else None,
            "routes": [
                {
                    "_id": str(r.id),
                    "routeName": r.route_name,
                    "routeNumber": r.route_number,
                    "vehicleNo": r.vehicle_no,
                    "driverName": r.driver_name,
                    "driverPhone": r.driver_phone,
                    "stops": [{"stopName": s.stop_name, "timing": s.timing, "fare": float(s.fare)} for s in r.stops.all()],
                }
                for r in routes
            ],
            "trips": [
                {
                    "_id": str(t.id),
                    "routeName": t.route.route_name,
                    "tripType": t.trip_type,
                    "vehiclePlate": t.vehicle.plate_number if t.vehicle else t.route.vehicle_no,
                    "driverName": t.driver.name if t.driver else t.route.driver_name,
                    "driverPhone": t.driver.phone if t.driver else t.route.driver_phone,
                    "attendantName": t.attendant_name,
                    "status": t.status,
                    "currentStop": t.current_stop,
                    "etaMinutes": t.eta_minutes,
                    "delayNote": t.delay_note,
                }
                for t in trips
            ],
        },
        "hostel": {
            "hostelName": hostel_alloc.room.hostel.name,
            "roomNumber": hostel_alloc.room.room_number,
            "bedNumber": hostel_alloc.bed_number,
            "monthlyFee": float(
                hostel_alloc.monthly_fee_override
                if hostel_alloc.monthly_fee_override is not None
                else hostel_alloc.room.monthly_fee
            ),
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
