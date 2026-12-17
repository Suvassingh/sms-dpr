from decimal import Decimal
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated

from core.permissions import is_role
from core.responses import fail, ok

from .models import BusRoute, BusTrip, Driver, Vehicle

ADMIN_ROLES = ("admin", "schooladmin", "school_admin", "platformadmin")


def _school(request):
    return getattr(request, "school", None) or request.user.school


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES, "teacher", "student", "parent")])
def vehicles_view(request):
    school = _school(request)
    if request.method == "GET":
        return ok([
            {"_id": str(v.id), "plateNumber": v.plate_number, "model": v.model, "capacity": v.capacity, "status": v.status}
            for v in Vehicle.objects.filter(school=school)
        ])
    if request.user.role not in ADMIN_ROLES:
        return fail("Only admin can add vehicles", 403)
    plate = (request.data.get("plateNumber") or "").strip()
    if not plate:
        return fail("plateNumber is required")
    v, created = Vehicle.objects.get_or_create(
        school=school,
        plate_number=plate,
        defaults={
            "model": request.data.get("model") or "",
            "capacity": int(request.data.get("capacity") or 40),
            "status": request.data.get("status") or "active",
        },
    )
    return ok(
        {"_id": str(v.id), "plateNumber": v.plate_number, "model": v.model, "capacity": v.capacity, "status": v.status},
        status_code=201 if created else 200,
    )


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES, "teacher")])
def drivers_view(request):
    school = _school(request)
    if request.method == "GET":
        qs = Driver.objects.filter(school=school).select_related("vehicle")
        return ok([
            {
                "_id": str(d.id),
                "name": d.name,
                "phone": d.phone,
                "licenseNumber": d.license_number,
                "licenseExpiry": d.license_expiry.isoformat() if d.license_expiry else None,
                "vehiclePlate": d.vehicle.plate_number if d.vehicle else "",
            }
            for d in qs
        ])
    if request.user.role not in ADMIN_ROLES:
        return fail("Only admin can add drivers", 403)
    name = (request.data.get("name") or "").strip()
    lic = (request.data.get("licenseNumber") or "").strip()
    if not name or not lic:
        return fail("name and licenseNumber are required")
    d = Driver.objects.create(
        school=school,
        name=name,
        phone=request.data.get("phone") or "",
        license_number=lic,
        license_expiry=request.data.get("licenseExpiry") or None,
        vehicle_id=request.data.get("vehicleId") or None,
    )
    return ok({"_id": str(d.id), "name": d.name, "licenseNumber": d.license_number}, status_code=201)


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES, "teacher", "student", "parent")])
def trips_view(request):
    school = _school(request)
    if request.method == "GET":
        qs = BusTrip.objects.filter(school=school).select_related("route", "vehicle", "driver")
        return ok([
            {
                "_id": str(t.id),
                "routeId": str(t.route_id),
                "routeName": t.route.route_name,
                "vehiclePlate": t.vehicle.plate_number if t.vehicle else "",
                "driverName": t.driver.name if t.driver else "",
                "status": t.status,
                "currentStop": t.current_stop,
                "latitude": float(t.latitude) if t.latitude is not None else None,
                "longitude": float(t.longitude) if t.longitude is not None else None,
                "updatedAt": t.updated_at.isoformat(),
            }
            for t in qs
        ])
    if request.user.role not in ADMIN_ROLES:
        return fail("Only admin can start trips", 403)
    route_id = request.data.get("routeId")
    if not route_id:
        return fail("routeId is required")
    t = BusTrip.objects.create(
        school=school,
        route_id=route_id,
        vehicle_id=request.data.get("vehicleId") or None,
        driver_id=request.data.get("driverId") or None,
        status=request.data.get("status") or "in_progress",
        current_stop=request.data.get("currentStop") or "",
    )
    return ok({"_id": str(t.id), "status": t.status, "currentStop": t.current_stop}, status_code=201)


@api_view(["PATCH"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES, "teacher")])
def trip_location_view(request, pk):
    t = BusTrip.objects.filter(id=pk, school=_school(request)).first()
    if not t:
        return fail("Trip not found", 404)
    if "status" in request.data:
        t.status = request.data["status"]
    if "currentStop" in request.data:
        t.current_stop = request.data["currentStop"]
    if "latitude" in request.data and request.data["latitude"] is not None:
        t.latitude = Decimal(str(request.data["latitude"]))
    if "longitude" in request.data and request.data["longitude"] is not None:
        t.longitude = Decimal(str(request.data["longitude"]))
    t.save()
    return ok({"_id": str(t.id), "status": t.status, "currentStop": t.current_stop})


@api_view(["PATCH", "DELETE"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES)])
def vehicle_detail_view(request, pk):
    v = Vehicle.objects.filter(id=pk, school=_school(request)).first()
    if not v:
        return fail("Vehicle not found", 404)
    if request.method == "DELETE":
        v.delete()
        return ok(message="Vehicle deleted")
    for field, attr in [("plateNumber", "plate_number"), ("model", "model"), ("capacity", "capacity"), ("status", "status")]:
        if field in request.data:
            setattr(v, attr, request.data[field])
    v.save()
    return ok({"_id": str(v.id), "plateNumber": v.plate_number, "model": v.model, "capacity": v.capacity, "status": v.status})


@api_view(["PATCH", "DELETE"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES)])
def driver_detail_view(request, pk):
    d = Driver.objects.filter(id=pk, school=_school(request)).first()
    if not d:
        return fail("Driver not found", 404)
    if request.method == "DELETE":
        d.delete()
        return ok(message="Driver deleted")
    for field, attr in [("name", "name"), ("phone", "phone"), ("licenseNumber", "license_number"), ("vehicleId", "vehicle_id")]:
        if field in request.data:
            setattr(d, attr, request.data[field] or None if field == "vehicleId" else request.data[field])
    d.save()
    return ok({"_id": str(d.id), "name": d.name, "licenseNumber": d.license_number})


@api_view(["DELETE"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES)])
def trip_detail_view(request, pk):
    t = BusTrip.objects.filter(id=pk, school=_school(request)).first()
    if not t:
        return fail("Trip not found", 404)
    t.delete()
    return ok(message="Trip deleted")


@api_view(["DELETE"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES)])
def route_delete_view(request, pk):
    r = BusRoute.objects.filter(id=pk, school=_school(request)).first()
    if not r:
        return fail("Route not found", 404)
    r.delete()
    return ok(message="Route deleted")


@api_view(["POST"])
@permission_classes([IsAuthenticated, is_role("admin", "schooladmin", "school_admin", "accountant")])
def sync_transport_fees_view(request):
    from django.utils import timezone
    from apps.fees.models import FeePayment
    from apps.transport.models import BusRoute

    school = getattr(request, "school", None) or request.user.school
    created = 0
    for route in BusRoute.objects.filter(school=school).prefetch_related("students", "stops"):
        fare = getattr(route, "monthly_fare", None)
        if fare is None:
            first_stop = route.stops.first()
            fare = first_stop.fare if first_stop else 0
        if not fare or float(fare) <= 0:
            continue
        title = f"Transport Fee - {route.route_name}"
        for stu in route.students.all():
            if not FeePayment.objects.filter(school=school, student=stu, title=title, status__in=["pending", "overdue", "paid"]).exists():
                FeePayment.objects.create(
                    school=school,
                    student=stu,
                    title=title,
                    amount=fare,
                    paid_amount=0,
                    due_date=timezone.localdate(),
                    status="pending",
                )
                created += 1
    return ok({"synced": created}, message=f"Synced {created} transport fee invoice(s).")
