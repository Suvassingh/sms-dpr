from datetime import date
from decimal import Decimal
from django.db import transaction
from django.db.models import Count
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated

from apps.accounts.models import StudentProfile
from apps.fees.models import FeePayment
from core.audit import log_audit
from core.permissions import is_role
from core.responses import fail, ok
from core.sequences import generate_receipt_no

from .models import BusRoute, BusTrip, Driver, TransportAssignment, Vehicle
from .views import resolve_transport_student

ADMIN_ROLES = ("admin", "schooladmin", "school_admin", "platformadmin")


def _school(request):
    return getattr(request, "school", None) or request.user.school


def _parse_date(val) -> date | None:
    if not val:
        return None
    if isinstance(val, date):
        return val
    try:
        return date.fromisoformat(str(val)[:10])
    except Exception:
        return None


def _serialize_vehicle(v: Vehicle, assigned_count: int = 0) -> dict:
    drv = v.drivers.filter(role_type="driver").first()
    att = v.drivers.filter(role_type="attendant").first()
    route_names = [r.route_name for r in v.routes.filter(is_active=True)]
    return {
        "_id": str(v.id),
        "id": str(v.id),
        "plateNumber": v.plate_number,
        "vehicleType": v.vehicle_type,
        "model": v.model,
        "capacity": v.capacity,
        "assignedStudents": assigned_count,
        "availableSeats": max(0, v.capacity - assigned_count),
        "fuelType": v.fuel_type,
        "insuranceExpiry": v.insurance_expiry.isoformat() if v.insurance_expiry else None,
        "fitnessExpiry": v.fitness_expiry.isoformat() if v.fitness_expiry else None,
        "gpsDeviceId": v.gps_device_id,
        "notes": v.notes,
        "driverName": drv.name if drv else "",
        "attendantName": (drv.attendant_name if (drv and drv.attendant_name) else (att.name if att else "")),
        "routes": route_names,
        "status": v.status,
    }


def _serialize_driver(d: Driver) -> dict:
    today = timezone.localdate()
    exp = d.license_expiry
    is_expired = bool(exp and exp < today)
    is_expiring_soon = bool(exp and 0 <= (exp - today).days <= 30)
    return {
        "_id": str(d.id),
        "id": str(d.id),
        "name": d.name,
        "roleType": d.role_type,
        "phone": d.phone,
        "licenseNumber": d.license_number,
        "licenseExpiry": exp.isoformat() if exp else None,
        "isLicenseExpired": is_expired,
        "isLicenseExpiringSoon": is_expiring_soon,
        "attendantName": d.attendant_name,
        "attendantPhone": d.attendant_phone,
        "emergencyContact": d.emergency_contact,
        "address": d.address,
        "status": d.status,
        "vehicleId": str(d.vehicle_id) if d.vehicle_id else None,
        "vehiclePlate": d.vehicle.plate_number if (d.vehicle_id and d.vehicle) else "",
    }


def _serialize_assignment(a: TransportAssignment) -> dict:
    stu = a.student
    veh_plate = a.vehicle.plate_number if (a.vehicle_id and a.vehicle) else a.route.vehicle_no
    return {
        "_id": str(a.id),
        "id": str(a.id),
        "studentId": str(stu.user_id),
        "studentProfileId": str(stu.id),
        "studentCode": stu.student_id,
        "studentName": stu.user.name if stu.user else stu.student_id,
        "className": stu.class_name,
        "section": stu.section,
        "routeId": str(a.route_id),
        "routeName": a.route.route_name,
        "routeNumber": a.route.route_number,
        "vehicleId": str(a.vehicle_id) if a.vehicle_id else (str(a.route.vehicle_id) if a.route.vehicle_id else None),
        "vehiclePlate": veh_plate,
        "pickupStop": a.pickup_stop,
        "dropStop": a.drop_stop,
        "monthlyFee": float(a.monthly_fee or 0),
        "isActive": a.is_active,
        "createdAt": a.created_at.isoformat() if a.created_at else None,
    }


def _serialize_trip(t: BusTrip) -> dict:
    stops = [
        {"stopName": s.stop_name, "timing": s.timing, "order": s.order}
        for s in t.route.stops.all()
    ]
    stop_names = [s["stopName"] for s in stops]
    cur = t.current_stop or ""
    next_stop = ""
    progress_pct = 100 if t.status == "completed" else 0
    if stop_names:
        if cur in stop_names:
            idx = stop_names.index(cur)
            next_stop = stop_names[idx + 1] if idx + 1 < len(stop_names) else "Destination Reached"
            if t.status != "completed":
                progress_pct = round(((idx + 1) / len(stop_names)) * 100)
        elif t.status == "in_progress":
            next_stop = stop_names[0]
            progress_pct = 15

    veh_plate = t.vehicle.plate_number if (t.vehicle_id and t.vehicle) else t.route.vehicle_no
    veh_model = t.vehicle.model if (t.vehicle_id and t.vehicle) else ""
    drv_name = t.driver.name if (t.driver_id and t.driver) else t.route.driver_name
    drv_phone = t.driver.phone if (t.driver_id and t.driver) else t.route.driver_phone
    att_name = t.attendant_name or (t.driver.attendant_name if (t.driver_id and t.driver) else "")

    return {
        "_id": str(t.id),
        "id": str(t.id),
        "routeId": str(t.route_id),
        "routeName": t.route.route_name,
        "routeNumber": t.route.route_number,
        "routeStops": stops,
        "tripType": t.trip_type,
        "vehicleId": str(t.vehicle_id) if t.vehicle_id else None,
        "vehiclePlate": veh_plate,
        "vehicleModel": veh_model,
        "driverId": str(t.driver_id) if t.driver_id else None,
        "driverName": drv_name,
        "driverPhone": drv_phone,
        "attendantName": att_name,
        "status": t.status,
        "currentStop": cur,
        "nextStop": next_stop,
        "progressPct": progress_pct,
        "etaMinutes": t.eta_minutes,
        "speedKmh": float(t.speed_kmh) if t.speed_kmh is not None else None,
        "delayNote": t.delay_note,
        "latitude": float(t.latitude) if t.latitude is not None else None,
        "longitude": float(t.longitude) if t.longitude is not None else None,
        "studentCount": t.route.students.count(),
        "startedAt": t.started_at.isoformat() if t.started_at else None,
        "completedAt": t.completed_at.isoformat() if t.completed_at else None,
        "updatedAt": t.updated_at.isoformat(),
    }


# ── TR-01: VEHICLE MANAGEMENT ────────────────────────────────────────────
@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES, "teacher", "student", "parent")])
def vehicles_view(request):
    school = _school(request)
    if request.method == "GET":
        counts = {
            str(row["vehicle_id"]): row["total"]
            for row in TransportAssignment.objects.filter(school=school, is_active=True, vehicle__isnull=False)
            .values("vehicle_id")
            .annotate(total=Count("id"))
        }
        qs = Vehicle.objects.filter(school=school).prefetch_related("drivers", "routes")
        return ok([_serialize_vehicle(v, counts.get(str(v.id), 0)) for v in qs])

    if request.user.role not in ADMIN_ROLES:
        return fail("Only admin can add vehicles", 403)
    plate = (request.data.get("plateNumber") or "").strip().upper()
    if not plate:
        return fail("plateNumber is required", 400)
    if Vehicle.objects.filter(school=school, plate_number__iexact=plate).exists():
        return fail(f"Vehicle '{plate}' is already registered.", 400)

    v = Vehicle.objects.create(
        school=school,
        plate_number=plate,
        vehicle_type=(request.data.get("vehicleType") or "bus").strip().lower(),
        model=(request.data.get("model") or "").strip(),
        capacity=max(1, int(request.data.get("capacity") or 40)),
        fuel_type=(request.data.get("fuelType") or "diesel").strip().lower(),
        insurance_expiry=_parse_date(request.data.get("insuranceExpiry")),
        fitness_expiry=_parse_date(request.data.get("fitnessExpiry")),
        gps_device_id=(request.data.get("gpsDeviceId") or "").strip(),
        notes=(request.data.get("notes") or "").strip(),
        status=(request.data.get("status") or "active").strip().lower(),
    )
    log_audit(request, "transport.vehicle_created", "Vehicle", str(v.id), {"plateNumber": v.plate_number})
    return ok(_serialize_vehicle(v, 0), message="Vehicle registered.", status_code=201)


@api_view(["GET", "PUT", "PATCH", "DELETE"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES)])
def vehicle_detail_view(request, pk):
    school = _school(request)
    v = Vehicle.objects.filter(id=pk, school=school).prefetch_related("drivers", "routes").first()
    if not v:
        return fail("Vehicle not found", 404)
    if request.method == "GET":
        cnt = TransportAssignment.objects.filter(school=school, vehicle=v, is_active=True).count()
        return ok(_serialize_vehicle(v, cnt))
    if request.method == "DELETE":
        plate = v.plate_number
        v.delete()
        log_audit(request, "transport.vehicle_deleted", "Vehicle", str(pk), {"plateNumber": plate})
        return ok(message="Vehicle deleted")

    if "plateNumber" in request.data:
        new_plate = (request.data.get("plateNumber") or "").strip().upper()
        if not new_plate:
            return fail("plateNumber cannot be empty", 400)
        if Vehicle.objects.filter(school=school, plate_number__iexact=new_plate).exclude(id=v.id).exists():
            return fail(f"Vehicle '{new_plate}' already exists.", 400)
        v.plate_number = new_plate

    for field, attr in [
        ("vehicleType", "vehicle_type"),
        ("model", "model"),
        ("fuelType", "fuel_type"),
        ("gpsDeviceId", "gps_device_id"),
        ("notes", "notes"),
        ("status", "status"),
    ]:
        if field in request.data and request.data[field] is not None:
            setattr(v, attr, str(request.data[field]).strip())
    if "capacity" in request.data and request.data["capacity"] is not None:
        v.capacity = max(1, int(request.data["capacity"]))
    if "insuranceExpiry" in request.data:
        v.insurance_expiry = _parse_date(request.data.get("insuranceExpiry"))
    if "fitnessExpiry" in request.data:
        v.fitness_expiry = _parse_date(request.data.get("fitnessExpiry"))
    v.save()
    log_audit(request, "transport.vehicle_updated", "Vehicle", str(v.id), {"plateNumber": v.plate_number})
    cnt = TransportAssignment.objects.filter(school=school, vehicle=v, is_active=True).count()
    return ok(_serialize_vehicle(v, cnt), message="Vehicle updated.")


# ── TR-05: DRIVER & ATTENDANT MANAGEMENT ─────────────────────────────────
@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES, "teacher")])
def drivers_view(request):
    school = _school(request)
    if request.method == "GET":
        qs = Driver.objects.filter(school=school).select_related("vehicle")
        role_type = (request.query_params.get("roleType") or "").strip().lower()
        if role_type in ("driver", "attendant"):
            qs = qs.filter(role_type=role_type)
        return ok([_serialize_driver(d) for d in qs])

    if request.user.role not in ADMIN_ROLES:
        return fail("Only admin can add drivers", 403)
    name = (request.data.get("name") or "").strip()
    role_type = (request.data.get("roleType") or "driver").strip().lower()
    if role_type not in ("driver", "attendant"):
        role_type = "driver"
    lic = (request.data.get("licenseNumber") or "").strip()
    if not name:
        return fail("Name is required.", 400)
    if role_type == "driver" and not lic:
        return fail("License number is required for drivers.", 400)

    veh = None
    vid = request.data.get("vehicleId")
    if vid:
        veh = Vehicle.objects.filter(id=vid, school=school).first()

    d = Driver.objects.create(
        school=school,
        name=name,
        role_type=role_type,
        phone=(request.data.get("phone") or "").strip(),
        license_number=lic,
        license_expiry=_parse_date(request.data.get("licenseExpiry")),
        attendant_name=(request.data.get("attendantName") or "").strip(),
        attendant_phone=(request.data.get("attendantPhone") or "").strip(),
        emergency_contact=(request.data.get("emergencyContact") or "").strip(),
        address=(request.data.get("address") or "").strip(),
        status=(request.data.get("status") or "active").strip().lower(),
        vehicle=veh,
    )
    log_audit(request, "transport.driver_created", "Driver", str(d.id), {"name": d.name, "roleType": d.role_type})
    return ok(_serialize_driver(d), message="Transport staff added.", status_code=201)


@api_view(["GET", "PUT", "PATCH", "DELETE"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES)])
def driver_detail_view(request, pk):
    school = _school(request)
    d = Driver.objects.filter(id=pk, school=school).select_related("vehicle").first()
    if not d:
        return fail("Driver not found", 404)
    if request.method == "GET":
        return ok(_serialize_driver(d))
    if request.method == "DELETE":
        name = d.name
        d.delete()
        log_audit(request, "transport.driver_deleted", "Driver", str(pk), {"name": name})
        return ok(message="Driver deleted")

    for field, attr in [
        ("name", "name"),
        ("roleType", "role_type"),
        ("phone", "phone"),
        ("licenseNumber", "license_number"),
        ("attendantName", "attendant_name"),
        ("attendantPhone", "attendant_phone"),
        ("emergencyContact", "emergency_contact"),
        ("address", "address"),
        ("status", "status"),
    ]:
        if field in request.data and request.data[field] is not None:
            setattr(d, attr, str(request.data[field]).strip())
    if "licenseExpiry" in request.data:
        d.license_expiry = _parse_date(request.data.get("licenseExpiry"))
    if "vehicleId" in request.data:
        vid = request.data.get("vehicleId")
        d.vehicle = Vehicle.objects.filter(id=vid, school=school).first() if vid else None
    d.save()
    log_audit(request, "transport.driver_updated", "Driver", str(d.id), {"name": d.name})
    return ok(_serialize_driver(d), message="Transport staff updated.")


# ── TR-03: STUDENT TRANSPORT ASSIGNMENTS ─────────────────────────────────
@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES, "accountant", "teacher")])
def transport_assignments_view(request):
    school = _school(request)
    if request.method == "GET":
        qs = (
            TransportAssignment.objects.filter(school=school, is_active=True)
            .select_related("student__user", "route__vehicle", "vehicle")
            .order_by("route__route_number", "student__class_name")
        )
        if request.query_params.get("routeId"):
            qs = qs.filter(route_id=request.query_params["routeId"])
        return ok([_serialize_assignment(a) for a in qs])

    if request.user.role not in ADMIN_ROLES:
        return fail("Only school admin can assign students to transport.", 403)

    route_id = request.data.get("routeId")
    route = BusRoute.objects.select_related("vehicle").prefetch_related("stops").filter(id=route_id, school=school).first()
    if not route:
        return fail("Transport route not found.", 404)

    sp = resolve_transport_student(school, request.data.get("studentId"))
    if not sp:
        return fail("Student not found. Select a valid student or enter STU-... ID.", 404)

    veh = None
    vid = request.data.get("vehicleId")
    if vid:
        veh = Vehicle.objects.filter(id=vid, school=school).first()
    if not veh:
        veh = route.vehicle

    existing = TransportAssignment.objects.filter(school=school, student=sp, is_active=True).select_related("route").first()
    reassign = bool(request.data.get("reassign", True))
    if existing and existing.route_id != route.id and not reassign:
        return fail(f"Student is already assigned to route '{existing.route.route_name}'.", 400)

    if veh:
        occupied = (
            TransportAssignment.objects.filter(school=school, vehicle=veh, is_active=True)
            .exclude(student=sp)
            .count()
        )
        if occupied >= veh.capacity:
            return fail(f"Vehicle {veh.plate_number} is at full capacity ({veh.capacity} seats).", 400)

    pickup_stop = (request.data.get("pickupStop") or "").strip()
    drop_stop = (request.data.get("dropStop") or pickup_stop).strip()

    default_fare = route.monthly_fare or Decimal("0")
    if pickup_stop:
        st = next((s for s in route.stops.all() if s.stop_name.lower() == pickup_stop.lower()), None)
        if st and st.fare > 0:
            default_fare = st.fare
    elif default_fare <= 0:
        first_st = route.stops.first()
        if first_st:
            default_fare = first_st.fare

    monthly_fee = (
        Decimal(str(request.data["monthlyFee"]))
        if request.data.get("monthlyFee") not in (None, "")
        else default_fare
    )

    with transaction.atomic():
        if existing and existing.route_id != route.id:
            existing.route.students.remove(sp)
            existing.is_active = False
            existing.save(update_fields=["is_active"])

        assign, _ = TransportAssignment.objects.update_or_create(
            school=school,
            student=sp,
            route=route,
            defaults={
                "vehicle": veh,
                "pickup_stop": pickup_stop,
                "drop_stop": drop_stop,
                "monthly_fee": monthly_fee,
                "is_active": True,
            },
        )
        route.students.add(sp)

    log_audit(
        request,
        "transport.assignment_saved",
        "TransportAssignment",
        str(assign.id),
        {"student": sp.student_id, "route": route.route_name, "monthlyFee": float(monthly_fee)},
    )
    assign = TransportAssignment.objects.select_related("student__user", "route__vehicle", "vehicle").get(pk=assign.pk)
    return ok(_serialize_assignment(assign), message="Student assigned to transport route.", status_code=201)


@api_view(["PUT", "PATCH", "DELETE"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES)])
def transport_assignment_detail_view(request, pk):
    school = _school(request)
    assign = (
        TransportAssignment.objects.select_related("student__user", "route__vehicle", "vehicle")
        .filter(id=pk, school=school)
        .first()
    )
    if not assign:
        return fail("Transport assignment not found.", 404)

    if request.method == "DELETE":
        with transaction.atomic():
            assign.route.students.remove(assign.student)
            assign.is_active = False
            assign.save(update_fields=["is_active"])
        log_audit(request, "transport.assignment_removed", "TransportAssignment", str(pk))
        return ok(message="Student unassigned from route.")

    if "routeId" in request.data and request.data["routeId"]:
        new_route = BusRoute.objects.select_related("vehicle").filter(id=request.data["routeId"], school=school).first()
        if not new_route:
            return fail("Route not found.", 404)
        if new_route.id != assign.route_id:
            assign.route.students.remove(assign.student)
            assign.route = new_route
            new_route.students.add(assign.student)
    if "vehicleId" in request.data:
        vid = request.data.get("vehicleId")
        assign.vehicle = Vehicle.objects.filter(id=vid, school=school).first() if vid else None
    if "pickupStop" in request.data:
        assign.pickup_stop = (request.data.get("pickupStop") or "").strip()
    if "dropStop" in request.data:
        assign.drop_stop = (request.data.get("dropStop") or "").strip()
    if "monthlyFee" in request.data and request.data["monthlyFee"] not in (None, ""):
        assign.monthly_fee = Decimal(str(request.data["monthlyFee"]))
    assign.save()
    return ok(_serialize_assignment(assign), message="Transport assignment updated.")


# ── TR-04: TRANSPORT FEE MANAGEMENT ──────────────────────────────────────
@api_view(["GET"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES, "accountant")])
def transport_fees_view(request):
    school = _school(request)
    qs = (
        FeePayment.objects.filter(school=school, title__istartswith="Transport Fee")
        .select_related("student__user")
        .order_by("-created_at")
    )
    if request.query_params.get("status"):
        qs = qs.filter(status=request.query_params["status"])

    records = list(qs[:300])
    total_billed = sum(float(f.amount or 0) for f in records)
    total_collected = sum(float(f.paid_amount or 0) for f in records)
    active_assigns = list(TransportAssignment.objects.filter(school=school, is_active=True))
    expected_monthly = sum(float(a.monthly_fee or 0) for a in active_assigns)

    items = [
        {
            "_id": str(f.id),
            "id": str(f.id),
            "studentId": str(f.student.user_id) if f.student else "",
            "studentCode": f.student.student_id if f.student else "",
            "studentName": f.student.user.name if (f.student and f.student.user) else "",
            "className": f.student.class_name if f.student else "",
            "title": f.title,
            "amount": float(f.amount or 0),
            "paidAmount": float(f.paid_amount or 0),
            "balance": max(0.0, float(f.amount or 0) - float(f.paid_amount or 0)),
            "status": f.status,
            "dueDate": f.due_date.isoformat() if f.due_date else None,
            "paidDate": f.paid_date.isoformat() if f.paid_date else None,
            "receiptNo": f.receipt_no or "",
            "paymentMode": f.payment_mode or "",
        }
        for f in records
    ]
    return ok(
        data=items,
        summary={
            "totalBilled": total_billed,
            "totalCollected": total_collected,
            "totalPending": max(0.0, total_billed - total_collected),
            "invoiceCount": len(items),
            "activeAssignments": len(active_assigns),
            "expectedMonthlyRevenue": expected_monthly,
        },
    )


@api_view(["POST"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES, "accountant")])
def sync_transport_fees_view(request):
    school = _school(request)
    billing_month = (request.data.get("billingMonth") or "").strip()
    due_date = _parse_date(request.data.get("dueDate")) or timezone.localdate()
    filter_route_id = request.data.get("routeId")

    created = 0
    seen_pairs: set[tuple[str, str]] = set()

    assign_qs = TransportAssignment.objects.filter(school=school, is_active=True).select_related("route", "student")
    if filter_route_id:
        assign_qs = assign_qs.filter(route_id=filter_route_id)

    for assign in assign_qs:
        route = assign.route
        fare = assign.monthly_fee
        if not fare or fare <= 0:
            first_stop = route.stops.first()
            fare = route.monthly_fare if route.monthly_fare > 0 else (first_stop.fare if first_stop else Decimal("0"))
        if not fare or fare <= 0:
            continue
        suffix = f" ({billing_month})" if billing_month else ""
        title = f"Transport Fee - {route.route_name}{suffix}"
        seen_pairs.add((str(route.id), str(assign.student_id)))
        if not FeePayment.objects.filter(
            school=school, student=assign.student, title=title, status__in=["pending", "partial", "overdue", "paid"]
        ).exists():
            FeePayment.objects.create(
                school=school,
                student=assign.student,
                title=title,
                amount=fare,
                paid_amount=0,
                due_date=due_date,
                status="pending",
            )
            created += 1

    # Fallback for routes with M2M students added directly without TransportAssignment rows
    routes_qs = BusRoute.objects.filter(school=school, is_active=True).prefetch_related("students", "stops")
    if filter_route_id:
        routes_qs = routes_qs.filter(id=filter_route_id)
    for route in routes_qs:
        first_stop = route.stops.first()
        fare = route.monthly_fare if route.monthly_fare > 0 else (first_stop.fare if first_stop else Decimal("0"))
        if not fare or float(fare) <= 0:
            continue
        suffix = f" ({billing_month})" if billing_month else ""
        title = f"Transport Fee - {route.route_name}{suffix}"
        for stu in route.students.all():
            if (str(route.id), str(stu.id)) in seen_pairs:
                continue
            if not FeePayment.objects.filter(
                school=school, student=stu, title=title, status__in=["pending", "partial", "overdue", "paid"]
            ).exists():
                FeePayment.objects.create(
                    school=school,
                    student=stu,
                    title=title,
                    amount=fare,
                    paid_amount=0,
                    due_date=due_date,
                    status="pending",
                )
                created += 1

    log_audit(request, "transport.fees_synced", "FeePayment", "", {"synced": created, "billingMonth": billing_month})
    return ok({"synced": created}, message=f"Synced {created} transport fee invoice(s).")


@api_view(["POST"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES, "accountant")])
def collect_transport_fee_view(request, pk):
    school = _school(request)
    fp = FeePayment.objects.select_related("student__user").filter(id=pk, school=school).first()
    if not fp:
        return fail("Transport fee invoice not found.", 404)
    pay_amt = Decimal(str(request.data.get("paidAmount") if request.data.get("paidAmount") is not None else (fp.amount - fp.paid_amount)))
    if pay_amt <= 0:
        return fail("Payment amount must be positive.", 400)
    new_paid = min(fp.amount, fp.paid_amount + pay_amt)
    fp.paid_amount = new_paid
    fp.payment_mode = (request.data.get("paymentMode") or "cash").strip()
    if new_paid >= fp.amount:
        fp.status = "paid"
        fp.paid_date = timezone.now()
        if not fp.receipt_no:
            fp.receipt_no = generate_receipt_no(school)
    else:
        fp.status = "partial"
    fp.save()
    log_audit(request, "transport.fee_collected", "FeePayment", str(fp.id), {"paidAmount": float(pay_amt), "status": fp.status})
    return ok(
        {"_id": str(fp.id), "status": fp.status, "paidAmount": float(fp.paid_amount), "receiptNo": fp.receipt_no or ""},
        message="Transport fee payment recorded.",
    )


# ── TR-05: LIVE BUS TRACKING & TRIPS ─────────────────────────────────────
@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES, "teacher", "student", "parent")])
def trips_view(request):
    school = _school(request)
    if request.method == "GET":
        qs = (
            BusTrip.objects.filter(school=school)
            .select_related("route", "vehicle", "driver")
            .prefetch_related("route__stops", "route__students")
        )
        if request.query_params.get("status"):
            qs = qs.filter(status=request.query_params["status"])
        return ok([_serialize_trip(t) for t in qs[:50]])

    if request.user.role not in ADMIN_ROLES:
        return fail("Only admin can start trips", 403)
    route_id = request.data.get("routeId")
    if not route_id:
        return fail("routeId is required", 400)
    route = BusRoute.objects.select_related("vehicle", "driver").prefetch_related("stops").filter(id=route_id, school=school).first()
    if not route:
        return fail("Route not found.", 404)

    veh = Vehicle.objects.filter(id=request.data["vehicleId"], school=school).first() if request.data.get("vehicleId") else route.vehicle
    drv = Driver.objects.filter(id=request.data["driverId"], school=school).first() if request.data.get("driverId") else route.driver
    first_stop = route.stops.first()
    cur_stop = (request.data.get("currentStop") or (first_stop.stop_name if first_stop else route.start_point) or "").strip()
    status_val = request.data.get("status") or "in_progress"

    t = BusTrip.objects.create(
        school=school,
        route=route,
        vehicle=veh,
        driver=drv,
        trip_type=(request.data.get("tripType") or "morning_pickup").strip(),
        status=status_val,
        current_stop=cur_stop,
        attendant_name=(request.data.get("attendantName") or (drv.attendant_name if drv else "")).strip(),
        eta_minutes=int(request.data["etaMinutes"]) if request.data.get("etaMinutes") not in (None, "") else None,
        speed_kmh=Decimal(str(request.data["speedKmh"])) if request.data.get("speedKmh") not in (None, "") else None,
        delay_note=(request.data.get("delayNote") or "").strip(),
        latitude=Decimal(str(request.data["latitude"])) if request.data.get("latitude") not in (None, "") else None,
        longitude=Decimal(str(request.data["longitude"])) if request.data.get("longitude") not in (None, "") else None,
        started_at=timezone.now() if status_val == "in_progress" else None,
    )
    t = BusTrip.objects.select_related("route", "vehicle", "driver").prefetch_related("route__stops", "route__students").get(pk=t.pk)
    return ok(_serialize_trip(t), message="Bus trip started.", status_code=201)


@api_view(["PATCH"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES, "teacher")])
def trip_location_view(request, pk):
    t = (
        BusTrip.objects.select_related("route", "vehicle", "driver")
        .prefetch_related("route__stops", "route__students")
        .filter(id=pk, school=_school(request))
        .first()
    )
    if not t:
        return fail("Trip not found", 404)

    if bool(request.data.get("advanceStop")):
        stop_names = [s.stop_name for s in t.route.stops.all()]
        if stop_names:
            if t.current_stop in stop_names:
                idx = stop_names.index(t.current_stop)
                if idx + 1 < len(stop_names):
                    t.current_stop = stop_names[idx + 1]
                else:
                    t.status = "completed"
                    t.completed_at = timezone.now()
                    t.eta_minutes = 0
            else:
                t.current_stop = stop_names[0]

    if "status" in request.data and request.data["status"]:
        t.status = request.data["status"]
        if t.status == "in_progress" and not t.started_at:
            t.started_at = timezone.now()
        elif t.status == "completed" and not t.completed_at:
            t.completed_at = timezone.now()
            t.eta_minutes = 0
    if "currentStop" in request.data and request.data["currentStop"] is not None:
        t.current_stop = str(request.data["currentStop"]).strip()
    if "attendantName" in request.data and request.data["attendantName"] is not None:
        t.attendant_name = str(request.data["attendantName"]).strip()
    if "delayNote" in request.data and request.data["delayNote"] is not None:
        t.delay_note = str(request.data["delayNote"]).strip()
    if "etaMinutes" in request.data:
        raw_eta = request.data.get("etaMinutes")
        t.eta_minutes = int(raw_eta) if raw_eta not in (None, "") else None
    if "speedKmh" in request.data:
        raw_spd = request.data.get("speedKmh")
        t.speed_kmh = Decimal(str(raw_spd)) if raw_spd not in (None, "") else None
    if "latitude" in request.data:
        raw_lat = request.data.get("latitude")
        t.latitude = Decimal(str(raw_lat)) if raw_lat not in (None, "") else None
    if "longitude" in request.data:
        raw_lng = request.data.get("longitude")
        t.longitude = Decimal(str(raw_lng)) if raw_lng not in (None, "") else None
    t.save()
    return ok(_serialize_trip(t), message="Bus tracking updated.")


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
    name = r.route_name
    r.delete()
    log_audit(request, "transport.route_deleted", "BusRoute", str(pk), {"routeName": name})
    return ok(message="Route deleted")
