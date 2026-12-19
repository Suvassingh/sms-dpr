from datetime import date
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated

from apps.accounts.models import StudentProfile
from apps.academics.models import TimetableEntry
from apps.attendance.models import StudentLeaveRequest
from apps.homework.models import Homework
from apps.transport.models import BusRoute, BusTrip
from core.permissions import is_role
from core.responses import fail, ok


def _school(request):
    return getattr(request, "school", None) or request.user.school


def _get_child(request):
    school = _school(request)
    qs = StudentProfile.objects.filter(school=school, parent__user=request.user).select_related("user")
    child_id = request.query_params.get("childId") or request.data.get("childId")
    if child_id:
        child = qs.filter(id=child_id).first()
    else:
        child = qs.first()
    return child


@api_view(["GET"])
@permission_classes([IsAuthenticated, is_role("parent")])
def parent_children_view(request):
    qs = StudentProfile.objects.filter(school=_school(request), parent__user=request.user).select_related("user")
    return ok([
        {
            "_id": str(c.id),
            "name": c.user.name if c.user else c.student_id,
            "studentId": c.student_id,
            "className": c.class_name,
            "section": c.section,
        }
        for c in qs
    ])


@api_view(["GET"])
@permission_classes([IsAuthenticated, is_role("parent")])
def parent_homework_view(request):
    child = _get_child(request)
    if not child:
        return ok([])
    qs = Homework.objects.filter(school=_school(request), class_name=child.class_name).order_by("-due_date")[:30]
    return ok([
        {
            "_id": str(h.id),
            "title": h.title,
            "subject": h.subject,
            "description": h.description,
            "dueDate": h.due_date.isoformat() if h.due_date else None,
        }
        for h in qs
    ])


@api_view(["GET"])
@permission_classes([IsAuthenticated, is_role("parent")])
def parent_timetable_view(request):
    child = _get_child(request)
    if not child or not child.class_ref_id:
        return ok([])
    qs = TimetableEntry.objects.filter(school=_school(request), class_ref=child.class_ref).order_by("day", "period_number")
    return ok([
        {
            "_id": str(s.id),
            "day": s.day,
            "subject": s.subject,
            "startTime": s.start_time,
            "endTime": s.end_time,
        }
        for s in qs
    ])


@api_view(["GET"])
@permission_classes([IsAuthenticated, is_role("parent")])
def parent_bus_tracking_view(request):
    child = _get_child(request)
    if not child:
        return ok({"routes": [], "trips": []})
    routes = BusRoute.objects.filter(school=_school(request), students=child)
    trips = BusTrip.objects.filter(school=_school(request), route__in=routes).select_related("route", "vehicle", "driver")[:10]
    return ok({
        "routes": [
            {"_id": str(r.id), "routeName": r.route_name, "routeNumber": r.route_number}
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
                "updatedAt": t.updated_at.isoformat(),
            }
            for t in trips
        ],
    })


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated, is_role("parent")])
def parent_leave_requests_view(request):
    child = _get_child(request)
    if not child:
        return fail("No linked child found", 404)
    if request.method == "GET":
        qs = StudentLeaveRequest.objects.filter(school=_school(request), student=child)
        return ok([
            {
                "_id": str(lr.id),
                "startDate": lr.start_date.isoformat(),
                "endDate": lr.end_date.isoformat(),
                "reason": lr.reason,
                "status": lr.status,
                "createdAt": lr.created_at.isoformat(),
            }
            for lr in qs
        ])
    start_date = request.data.get("startDate")
    end_date = request.data.get("endDate")
    reason = (request.data.get("reason") or "").strip()
    if not start_date or not end_date or not reason:
        return fail("startDate, endDate, and reason are required")
    lr = StudentLeaveRequest.objects.create(
        school=_school(request),
        student=child,
        parent=request.user,
        start_date=date.fromisoformat(str(start_date)),
        end_date=date.fromisoformat(str(end_date)),
        reason=reason,
    )
    return ok({"_id": str(lr.id), "status": lr.status}, status_code=201)
