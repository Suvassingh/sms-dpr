from decimal import Decimal
from django.db import transaction
from django.db.models import Q
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView
from apps.accounts.models import StudentProfile
from apps.transport.models import BusRoute, BusStop, Driver, TransportAssignment, Vehicle
from core.audit import log_audit
from core.permissions import is_role
from core.responses import fail, ok

ADMIN_ROLES = ("admin", "schooladmin", "school_admin", "platformadmin")


def _school(request):
    return getattr(request, "school", None) or request.user.school


def resolve_transport_student(school, raw_id) -> StudentProfile | None:
    if not raw_id:
        return None
    s_raw = str(raw_id).strip()
    sp = StudentProfile.objects.select_related("user").filter(
        school=school, student_id__iexact=s_raw
    ).first()
    if sp:
        return sp
    try:
        return (
            StudentProfile.objects.select_related("user")
            .filter(school=school)
            .filter(Q(user_id=s_raw) | Q(id=s_raw))
            .first()
        )
    except Exception:
        return None


def _serialize_route(r: BusRoute) -> dict:
    stops = [
        {
            "_id": str(s.id),
            "id": str(s.id),
            "stopName": s.stop_name,
            "timing": s.timing,
            "fare": float(s.fare),
            "order": s.order,
        }
        for s in r.stops.all()
    ]
    students = [
        {
            "_id": str(sp.user_id),
            "id": str(sp.user_id),
            "profileId": str(sp.id),
            "name": sp.user.name if sp.user else sp.student_id,
            "studentId": sp.student_id,
            "class": sp.class_name,
            "section": sp.section,
        }
        for sp in r.students.select_related("user").all()
    ]
    veh_no = r.vehicle.plate_number if (r.vehicle_id and r.vehicle) else r.vehicle_no
    drv_name = r.driver.name if (r.driver_id and r.driver) else r.driver_name
    drv_phone = r.driver.phone if (r.driver_id and r.driver) else r.driver_phone
    att_name = r.driver.attendant_name if (r.driver_id and r.driver) else ""
    return {
        "_id": str(r.id),
        "id": str(r.id),
        "school": str(r.school_id),
        "routeName": r.route_name,
        "routeNumber": r.route_number,
        "startPoint": r.start_point,
        "endPoint": r.end_point,
        "morningDeparture": r.morning_departure,
        "afternoonDeparture": r.afternoon_departure,
        "monthlyFare": float(r.monthly_fare or 0),
        "vehicleId": str(r.vehicle_id) if r.vehicle_id else None,
        "vehicleNo": veh_no,
        "vehicleCapacity": r.vehicle.capacity if (r.vehicle_id and r.vehicle) else None,
        "driverId": str(r.driver_id) if r.driver_id else None,
        "driverName": drv_name,
        "driverPhone": drv_phone,
        "attendantName": att_name,
        "stops": stops,
        "students": students,
        "studentCount": len(students),
        "isActive": r.is_active,
        "createdAt": r.created_at.isoformat() if r.created_at else None,
    }


def _sync_stops(route: BusRoute, stops_data: list):
    route.stops.all().delete()
    clean = []
    for idx, s in enumerate(stops_data):
        sname = (s.get("stopName") or "").strip()
        if not sname:
            continue
        clean.append(
            BusStop(
                route=route,
                stop_name=sname,
                timing=(s.get("timing") or "").strip(),
                fare=Decimal(str(s.get("fare") or 0)),
                order=idx,
            )
        )
    if clean:
        BusStop.objects.bulk_create(clean)


def _apply_route_refs(school, data: dict) -> tuple[Vehicle | None, Driver | None, str, str, str]:
    veh = None
    drv = None
    vid = data.get("vehicleId")
    did = data.get("driverId")
    if vid:
        veh = Vehicle.objects.filter(id=vid, school=school).first()
    elif data.get("vehicleNo"):
        veh = Vehicle.objects.filter(plate_number__iexact=str(data["vehicleNo"]).strip(), school=school).first()
    if did:
        drv = Driver.objects.filter(id=did, school=school).first()
    elif data.get("driverName"):
        drv = Driver.objects.filter(name__iexact=str(data["driverName"]).strip(), school=school).first()

    if drv and not veh and drv.vehicle_id:
        veh = drv.vehicle

    veh_no = (data.get("vehicleNo") or (veh.plate_number if veh else "") or "").strip()
    drv_name = (data.get("driverName") or (drv.name if drv else "") or "").strip()
    drv_phone = (data.get("driverPhone") or (drv.phone if drv else "") or "").strip()
    return veh, drv, veh_no, drv_name, drv_phone


class TransportListCreateView(APIView):
    def get_permissions(self):
        if self.request.method == "POST":
            return [is_role(*ADMIN_ROLES)()]
        return [IsAuthenticated()]

    def get(self, request):
        school = _school(request)
        qs = BusRoute.objects.filter(school=school).select_related("vehicle", "driver").prefetch_related("stops", "students__user")
        if str(request.query_params.get("includeInactive", "")).lower() not in ("true", "1"):
            qs = qs.filter(is_active=True)
        return ok(data=[_serialize_route(r) for r in qs.order_by("route_number", "route_name")])

    def post(self, request):
        school = _school(request)
        r_name = (request.data.get("routeName") or "").strip()
        r_num = (request.data.get("routeNumber") or "").strip()
        if not r_name or not r_num:
            return fail("routeName and routeNumber are required.", 400)

        veh, drv, veh_no, drv_name, drv_phone = _apply_route_refs(school, request.data)
        with transaction.atomic():
            route = BusRoute.objects.create(
                school=school,
                route_name=r_name,
                route_number=r_num,
                start_point=(request.data.get("startPoint") or "").strip(),
                end_point=(request.data.get("endPoint") or "").strip(),
                morning_departure=(request.data.get("morningDeparture") or "").strip(),
                afternoon_departure=(request.data.get("afternoonDeparture") or "").strip(),
                monthly_fare=Decimal(str(request.data.get("monthlyFare") or 0)),
                vehicle=veh,
                driver=drv,
                driver_name=drv_name,
                driver_phone=drv_phone,
                vehicle_no=veh_no,
                is_active=bool(request.data.get("isActive", True)),
            )
            if isinstance(request.data.get("stops"), list):
                _sync_stops(route, request.data["stops"])
        log_audit(request, "transport.route_created", "BusRoute", str(route.id), {"routeName": route.route_name})
        route = BusRoute.objects.select_related("vehicle", "driver").prefetch_related("stops", "students__user").get(pk=route.pk)
        return ok(data=_serialize_route(route), message="Route created.", status_code=201)


@api_view(["PUT", "PATCH"])
@permission_classes([is_role(*ADMIN_ROLES)])
def update_route(request, pk):
    school = _school(request)
    route = BusRoute.objects.filter(id=pk, school=school).first()
    if not route:
        return fail("Route not found.", 404)
    with transaction.atomic():
        for body_key, field in [
            ("routeName", "route_name"),
            ("routeNumber", "route_number"),
            ("startPoint", "start_point"),
            ("endPoint", "end_point"),
            ("morningDeparture", "morning_departure"),
            ("afternoonDeparture", "afternoon_departure"),
            ("driverName", "driver_name"),
            ("driverPhone", "driver_phone"),
            ("vehicleNo", "vehicle_no"),
            ("isActive", "is_active"),
        ]:
            if body_key in request.data and request.data[body_key] is not None:
                setattr(route, field, request.data[body_key])
        if "monthlyFare" in request.data and request.data["monthlyFare"] is not None:
            route.monthly_fare = Decimal(str(request.data["monthlyFare"] or 0))
        if any(k in request.data for k in ("vehicleId", "driverId", "vehicleNo", "driverName")):
            veh, drv, veh_no, drv_name, drv_phone = _apply_route_refs(school, request.data)
            if "vehicleId" in request.data or veh:
                route.vehicle = veh
            if "driverId" in request.data or drv:
                route.driver = drv
            if veh_no:
                route.vehicle_no = veh_no
            if drv_name:
                route.driver_name = drv_name
            if drv_phone:
                route.driver_phone = drv_phone
        route.save()
        if isinstance(request.data.get("stops"), list):
            _sync_stops(route, request.data["stops"])
    log_audit(request, "transport.route_updated", "BusRoute", str(route.id), {"routeName": route.route_name})
    route = BusRoute.objects.select_related("vehicle", "driver").prefetch_related("stops", "students__user").get(pk=route.pk)
    return ok(data=_serialize_route(route), message="Route updated.")


@api_view(["POST"])
@permission_classes([is_role(*ADMIN_ROLES)])
def assign_student_to_route(request, pk):
    school = _school(request)
    route = BusRoute.objects.select_related("vehicle").prefetch_related("stops").filter(id=pk, school=school).first()
    if not route:
        return fail("Route not found.", 404)
    sp = resolve_transport_student(school, request.data.get("studentId"))
    if not sp:
        return fail("Student not found.", 404)

    pickup_stop = (request.data.get("pickupStop") or "").strip()
    stop_fare = None
    if pickup_stop:
        matched_stop = next((s for s in route.stops.all() if s.stop_name.lower() == pickup_stop.lower()), None)
        if matched_stop and matched_stop.fare > 0:
            stop_fare = matched_stop.fare
    if stop_fare is None:
        first_stop = route.stops.first()
        stop_fare = route.monthly_fare if route.monthly_fare > 0 else (first_stop.fare if first_stop else Decimal("0"))

    fee_val = Decimal(str(request.data["monthlyFee"])) if request.data.get("monthlyFee") is not None else stop_fare
    with transaction.atomic():
        route.students.add(sp)
        TransportAssignment.objects.update_or_create(
            school=school,
            student=sp,
            route=route,
            defaults={
                "vehicle": route.vehicle,
                "pickup_stop": pickup_stop,
                "drop_stop": (request.data.get("dropStop") or pickup_stop).strip(),
                "monthly_fee": fee_val,
                "is_active": True,
            },
        )
    log_audit(request, "transport.student_assigned", "BusRoute", str(route.id), {"student": sp.student_id})
    return ok(message="Student assigned to route.")
