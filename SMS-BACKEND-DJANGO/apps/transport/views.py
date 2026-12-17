from decimal import Decimal
from django.db import transaction
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView
from apps.accounts.models import StudentProfile
from apps.transport.models import BusRoute, BusStop
from core.permissions import is_role
from core.responses import fail, ok


def _serialize_route(r: BusRoute) -> dict:
    return {
        "_id": str(r.id),
        "id": str(r.id),
        "school": str(r.school_id),
        "routeName": r.route_name,
        "routeNumber": r.route_number,
        "driverName": r.driver_name,
        "driverPhone": r.driver_phone,
        "vehicleNo": r.vehicle_no,
        "stops": [
            {
                "_id": str(s.id),
                "stopName": s.stop_name,
                "timing": s.timing,
                "fare": float(s.fare),
            }
            for s in r.stops.all()
        ],
        "students": [
            {
                "_id": str(sp.user_id),
                "name": sp.user.name,
                "studentId": sp.student_id,
                "class": sp.class_name,
            }
            for sp in r.students.select_related("user").all()
        ],
        "isActive": r.is_active,
        "createdAt": r.created_at.isoformat() if r.created_at else None,
    }


def _sync_stops(route: BusRoute, stops_data: list):
    route.stops.all().delete()
    BusStop.objects.bulk_create(
        [
            BusStop(
                route=route,
                stop_name=s.get("stopName") or "",
                timing=s.get("timing") or "",
                fare=Decimal(str(s.get("fare") or 0)),
                order=idx,
            )
            for idx, s in enumerate(stops_data)
        ]
    )


class TransportListCreateView(APIView):
    def get_permissions(self):
        if self.request.method == "POST":
            return [is_role("schooladmin")()]
        return [IsAuthenticated()]

    def get(self, request):
        routes = (
            BusRoute.objects.filter(school=request.school, is_active=True)
            .prefetch_related("stops", "students__user")
        )
        return ok(data=[_serialize_route(r) for r in routes])

    def post(self, request):
        with transaction.atomic():
            route = BusRoute.objects.create(
                school=request.school,
                route_name=request.data.get("routeName") or "",
                route_number=request.data.get("routeNumber") or "",
                driver_name=request.data.get("driverName") or "",
                driver_phone=request.data.get("driverPhone") or "",
                vehicle_no=request.data.get("vehicleNo") or "",
            )
            if isinstance(request.data.get("stops"), list):
                _sync_stops(route, request.data["stops"])
        return ok(data=_serialize_route(route), message="Route created.", status_code=201)


@api_view(["PUT"])
@permission_classes([is_role("schooladmin")])
def update_route(request, pk):
    route = BusRoute.objects.filter(id=pk, school=request.school).first()
    if not route:
        return fail("Route not found.", 404)
    with transaction.atomic():
        for body_key, field in [
            ("routeName", "route_name"),
            ("routeNumber", "route_number"),
            ("driverName", "driver_name"),
            ("driverPhone", "driver_phone"),
            ("vehicleNo", "vehicle_no"),
            ("isActive", "is_active"),
        ]:
            if body_key in request.data and request.data[body_key] is not None:
                setattr(route, field, request.data[body_key])
        route.save()
        if isinstance(request.data.get("stops"), list):
            _sync_stops(route, request.data["stops"])
    route = BusRoute.objects.prefetch_related("stops", "students__user").get(pk=route.pk)
    return ok(data=_serialize_route(route), message="Route updated.")


@api_view(["POST"])
@permission_classes([is_role("schooladmin")])
def assign_student_to_route(request, pk):
    route = BusRoute.objects.filter(id=pk, school=request.school).first()
    if not route:
        return fail("Route not found.", 404)
    student_id = request.data.get("studentId")
    sp = StudentProfile.objects.filter(user_id=student_id, school=request.school).first()
    if not sp:
        return fail("Student not found.", 404)
    route.students.add(sp)
    return ok(message="Student assigned to route.")
