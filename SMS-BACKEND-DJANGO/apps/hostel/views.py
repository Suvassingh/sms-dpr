import csv
import io
from datetime import date
from decimal import Decimal
from django.db import transaction
from django.db.models import Count, Q
from django.http import HttpResponse
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.renderers import JSONRenderer
from rest_framework.views import APIView

from apps.accounts.models import StudentProfile
from apps.fees.models import FeePayment
from core.audit import log_audit
from core.permissions import is_role
from core.responses import fail, ok
from core.sequences import generate_receipt_no

from .models import Hostel, HostelRoom, RoomAllocation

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


def _resolve_student(school, raw_id) -> StudentProfile | None:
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
            .filter(Q(id=s_raw) | Q(user_id=s_raw))
            .first()
        )
    except Exception:
        return None


def _serialize_room(r: HostelRoom, active_allocs: list[RoomAllocation] | None = None) -> dict:
    allocs = active_allocs if active_allocs is not None else list(r.allocations.filter(is_active=True))
    occupied = len(allocs)
    occupied_beds = [a.bed_number for a in allocs if a.bed_number]
    return {
        "_id": str(r.id),
        "id": str(r.id),
        "hostelId": str(r.hostel_id),
        "hostelName": r.hostel.name,
        "hostelType": r.hostel.hostel_type,
        "roomNumber": r.room_number,
        "floor": r.floor,
        "roomType": r.room_type,
        "capacity": r.capacity,
        "occupied": occupied,
        "availableBeds": max(0, r.capacity - occupied),
        "occupiedBeds": occupied_beds,
        "monthlyFee": float(r.monthly_fee),
        "status": r.status,
    }


def _serialize_allocation(a: RoomAllocation) -> dict:
    stu = a.student
    eff_fee = a.monthly_fee_override if a.monthly_fee_override is not None else a.room.monthly_fee
    return {
        "_id": str(a.id),
        "id": str(a.id),
        "roomId": str(a.room_id),
        "roomNumber": a.room.room_number,
        "floor": a.room.floor,
        "hostelId": str(a.room.hostel_id),
        "hostelName": a.room.hostel.name,
        "hostelType": a.room.hostel.hostel_type,
        "studentId": str(a.student_id),
        "studentUserId": str(stu.user_id) if stu else "",
        "studentCode": stu.student_id if stu else "",
        "studentName": stu.user.name if (stu and stu.user) else (stu.student_id if stu else ""),
        "className": stu.class_name if stu else "",
        "section": stu.section if stu else "",
        "gender": stu.gender if stu else "",
        "bedNumber": a.bed_number,
        "monthlyFee": float(eff_fee or 0),
        "monthlyFeeOverride": float(a.monthly_fee_override) if a.monthly_fee_override is not None else None,
        "allocatedDate": a.allocated_date.isoformat() if a.allocated_date else (a.created_at.date().isoformat() if a.created_at else None),
        "vacatedDate": a.vacated_date.isoformat() if a.vacated_date else None,
        "notes": a.notes,
        "isActive": a.is_active,
    }


# ── HOSTELS & ROOMS CRUD ─────────────────────────────────────────────────
@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES, "teacher", "accountant")])
def hostels_view(request):
    school = _school(request)
    if request.method == "GET":
        hostels = list(Hostel.objects.filter(school=school).prefetch_related("rooms__allocations"))
        out = []
        for h in hostels:
            rooms = list(h.rooms.all())
            cap = sum(rm.capacity for rm in rooms)
            occ = sum(sum(1 for al in rm.allocations.all() if al.is_active) for rm in rooms)
            out.append({
                "_id": str(h.id),
                "id": str(h.id),
                "name": h.name,
                "hostelType": h.hostel_type,
                "wardenName": h.warden_name,
                "wardenPhone": h.warden_phone,
                "address": h.address,
                "isActive": h.is_active,
                "roomCount": len(rooms),
                "totalCapacity": cap,
                "totalOccupied": occ,
            })
        return ok(out)

    if request.user.role not in ADMIN_ROLES:
        return fail("Only admin can create hostels.", 403)
    name = (request.data.get("name") or "").strip()
    if not name:
        return fail("Hostel name is required.", 400)
    h, created = Hostel.objects.get_or_create(
        school=school,
        name=name,
        defaults={
            "hostel_type": (request.data.get("hostelType") or "coed").strip().lower(),
            "warden_name": (request.data.get("wardenName") or "").strip(),
            "warden_phone": (request.data.get("wardenPhone") or "").strip(),
            "address": (request.data.get("address") or "").strip(),
            "is_active": bool(request.data.get("isActive", True)),
        },
    )
    log_audit(request, "hostel.created", "Hostel", str(h.id), {"name": h.name})
    return ok(
        {
            "_id": str(h.id),
            "id": str(h.id),
            "name": h.name,
            "hostelType": h.hostel_type,
            "wardenName": h.warden_name,
            "wardenPhone": h.warden_phone,
            "address": h.address,
            "isActive": h.is_active,
        },
        status_code=201 if created else 200,
    )


@api_view(["PUT", "PATCH", "DELETE"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES)])
def hostel_detail_view(request, pk):
    school = _school(request)
    h = Hostel.objects.filter(id=pk, school=school).first()
    if not h:
        return fail("Hostel not found.", 404)
    if request.method == "DELETE":
        if RoomAllocation.objects.filter(school=school, room__hostel=h, is_active=True).exists():
            return fail("Cannot delete hostel with active student allocations. Vacate rooms first.", 400)
        name = h.name
        h.delete()
        log_audit(request, "hostel.deleted", "Hostel", str(pk), {"name": name})
        return ok(message="Hostel deleted.")

    if "name" in request.data:
        new_name = (request.data.get("name") or "").strip()
        if not new_name:
            return fail("Hostel name cannot be empty.", 400)
        if Hostel.objects.filter(school=school, name__iexact=new_name).exclude(id=h.id).exists():
            return fail(f"Hostel '{new_name}' already exists.", 400)
        h.name = new_name
    for key, attr in [
        ("hostelType", "hostel_type"),
        ("wardenName", "warden_name"),
        ("wardenPhone", "warden_phone"),
        ("address", "address"),
    ]:
        if key in request.data and request.data[key] is not None:
            setattr(h, attr, str(request.data[key]).strip())
    if "isActive" in request.data:
        h.is_active = bool(request.data["isActive"])
    h.save()
    log_audit(request, "hostel.updated", "Hostel", str(h.id), {"name": h.name})
    return ok(
        {
            "_id": str(h.id),
            "name": h.name,
            "hostelType": h.hostel_type,
            "wardenName": h.warden_name,
            "wardenPhone": h.warden_phone,
            "address": h.address,
            "isActive": h.is_active,
        },
        message="Hostel updated.",
    )


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES, "teacher", "accountant")])
def rooms_view(request):
    school = _school(request)
    if request.method == "GET":
        qs = HostelRoom.objects.filter(school=school).select_related("hostel").prefetch_related("allocations")
        if request.query_params.get("hostelId"):
            qs = qs.filter(hostel_id=request.query_params["hostelId"])
        return ok([
            _serialize_room(r, [a for a in r.allocations.all() if a.is_active])
            for r in qs
        ])

    if request.user.role not in ADMIN_ROLES:
        return fail("Only admin can create rooms.", 403)
    hostel_id = request.data.get("hostelId")
    room_number = (request.data.get("roomNumber") or "").strip()
    if not hostel_id or not room_number:
        return fail("hostelId and roomNumber are required.", 400)
    hostel = Hostel.objects.filter(id=hostel_id, school=school).first()
    if not hostel:
        return fail("Selected hostel not found.", 404)
    if HostelRoom.objects.filter(hostel=hostel, room_number__iexact=room_number).exists():
        return fail(f"Room '{room_number}' already exists in {hostel.name}.", 400)

    try:
        cap = int(request.data.get("capacity") or 2)
        fee = Decimal(str(request.data.get("monthlyFee") or 0))
    except Exception:
        return fail("Capacity and monthly fee must be valid numbers.", 400)
    if cap < 1 or fee < 0:
        return fail("Capacity must be at least 1 and monthly fee cannot be negative.", 400)

    r = HostelRoom.objects.create(
        school=school,
        hostel=hostel,
        room_number=room_number,
        floor=(request.data.get("floor") or "Ground").strip(),
        room_type=(request.data.get("roomType") or "standard").strip().lower(),
        capacity=cap,
        monthly_fee=fee,
        status=(request.data.get("status") or "available").strip().lower(),
    )
    log_audit(request, "hostel.room_created", "HostelRoom", str(r.id), {"hostel": hostel.name, "roomNumber": r.room_number})
    return ok(_serialize_room(r, []), message="Room created.", status_code=201)


@api_view(["PUT", "PATCH", "DELETE"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES)])
def room_detail_view(request, pk):
    school = _school(request)
    r = HostelRoom.objects.select_related("hostel").filter(id=pk, school=school).first()
    if not r:
        return fail("Room not found.", 404)

    active_allocs = list(r.allocations.filter(is_active=True))
    if request.method == "DELETE":
        if active_allocs:
            return fail(f"Cannot delete Room {r.room_number} while {len(active_allocs)} student(s) are allocated.", 400)
        r.delete()
        log_audit(request, "hostel.room_deleted", "HostelRoom", str(pk))
        return ok(message="Room deleted.")

    if "roomNumber" in request.data:
        rn = (request.data.get("roomNumber") or "").strip()
        if not rn:
            return fail("Room number cannot be empty.", 400)
        if HostelRoom.objects.filter(hostel=r.hostel, room_number__iexact=rn).exclude(id=r.id).exists():
            return fail(f"Room '{rn}' already exists in {r.hostel.name}.", 400)
        r.room_number = rn
    if "capacity" in request.data and request.data["capacity"] is not None:
        new_cap = int(request.data["capacity"])
        if new_cap < len(active_allocs):
            return fail(f"Cannot set capacity ({new_cap}) below current occupancy ({len(active_allocs)}).", 400)
        r.capacity = max(1, new_cap)
    if "monthlyFee" in request.data and request.data["monthlyFee"] is not None:
        r.monthly_fee = Decimal(str(request.data["monthlyFee"]))
    for key, attr in [("floor", "floor"), ("roomType", "room_type"), ("status", "status")]:
        if key in request.data and request.data[key] is not None:
            setattr(r, attr, str(request.data[key]).strip())
    r.save()
    return ok(_serialize_room(r, active_allocs), message="Room updated.")


# ── HM-03: MODERNIZED ROOM ALLOCATION WITH STRICT VALIDATION ─────────────
@api_view(["GET"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES, "accountant", "teacher")])
def eligible_students_view(request):
    school = _school(request)
    active_map = {
        str(a.student_id): {
            "allocationId": str(a.id),
            "hostelName": a.room.hostel.name,
            "roomNumber": a.room.room_number,
            "bedNumber": a.bed_number,
        }
        for a in RoomAllocation.objects.filter(school=school, is_active=True).select_related("room__hostel")
    }
    students = (
        StudentProfile.objects.filter(school=school, user__is_active=True)
        .select_related("user")
        .order_by("class_name", "roll_number")
    )
    data = []
    for s in students:
        cur = active_map.get(str(s.id))
        data.append({
            "_id": str(s.id),
            "id": str(s.id),
            "userId": str(s.user_id),
            "studentId": s.student_id,
            "name": s.user.name if s.user else s.student_id,
            "className": s.class_name,
            "section": s.section,
            "gender": s.gender,
            "hasActiveAllocation": cur is not None,
            "currentAllocation": cur,
        })
    return ok(data)


def _next_available_bed(capacity: int, occupied_beds: set[str]) -> str:
    for idx in range(1, capacity + 1):
        label = f"B{idx}"
        if label.upper() not in occupied_beds:
            return label
    return f"B{len(occupied_beds) + 1}"


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES, "accountant")])
def allocations_view(request):
    school = _school(request)
    if request.method == "GET":
        qs = RoomAllocation.objects.filter(school=school).select_related(
            "room", "room__hostel", "student", "student__user"
        )
        if str(request.query_params.get("includeHistory", "")).lower() not in ("true", "1"):
            qs = qs.filter(is_active=True)
        if request.query_params.get("hostelId"):
            qs = qs.filter(room__hostel_id=request.query_params["hostelId"])
        return ok([_serialize_allocation(a) for a in qs])

    if request.user.role not in ADMIN_ROLES:
        return fail("Only admin can allocate hostel rooms.", 403)

    room_id = request.data.get("roomId")
    student_raw = request.data.get("studentId")
    if not room_id or not student_raw:
        return fail("Please select both a hostel room and a student.", 400)

    try:
        room = HostelRoom.objects.select_related("hostel").filter(id=room_id, school=school).first()
    except Exception:
        room = None
    if not room:
        return fail("Selected hostel room was not found.", 404)
    if room.status == "maintenance":
        return fail(f"Room {room.room_number} is currently under maintenance.", 400)

    student = _resolve_student(school, student_raw)
    if not student:
        return fail("Selected student was not found. Choose a valid student from the list.", 404)

    # Gender compatibility check for non-coed hostels
    allow_override = bool(request.data.get("allowGenderOverride", False))
    if not allow_override:
        if room.hostel.hostel_type == "boys" and student.gender == "female":
            return fail(f"Cannot assign female student '{student.user.name}' to Boys hostel '{room.hostel.name}'.", 400)
        if room.hostel.hostel_type == "girls" and student.gender == "male":
            return fail(f"Cannot assign male student '{student.user.name}' to Girls hostel '{room.hostel.name}'.", 400)

    transfer = bool(request.data.get("transfer", False))
    with transaction.atomic():
        room = HostelRoom.objects.select_for_update().get(pk=room.pk)
        existing = (
            RoomAllocation.objects.select_for_update()
            .filter(school=school, student=student, is_active=True)
            .first()
        )
        if existing:
            if not transfer:
                ex_room = HostelRoom.objects.select_related("hostel").get(pk=existing.room_id)
                return fail(
                    f"{student.user.name} is already allocated to {ex_room.hostel.name} Room {ex_room.room_number}. Vacate or enable Room Transfer.",
                    400,
                )
            existing.is_active = False
            existing.vacated_date = timezone.localdate()
            existing.save(update_fields=["is_active", "vacated_date"])

        active_in_room = list(RoomAllocation.objects.filter(room=room, is_active=True))
        if len(active_in_room) >= room.capacity:
            return fail(f"Room {room.room_number} is full ({room.capacity}/{room.capacity} beds occupied).", 400)

        occupied_beds = {(al.bed_number or "").strip().upper() for al in active_in_room if al.bed_number}
        bed_raw = (request.data.get("bedNumber") or "").strip()
        if bed_raw:
            if bed_raw.upper() in occupied_beds:
                return fail(f"Bed '{bed_raw}' in Room {room.room_number} is already occupied.", 400)
            bed_number = bed_raw
        else:
            bed_number = _next_available_bed(room.capacity, occupied_beds)

        fee_override = None
        if request.data.get("monthlyFeeOverride") not in (None, ""):
            try:
                fee_override = Decimal(str(request.data["monthlyFeeOverride"]))
                if fee_override < 0:
                    return fail("Monthly fee override cannot be negative.", 400)
            except Exception:
                return fail("Invalid monthly fee override.", 400)

        alloc = RoomAllocation.objects.create(
            school=school,
            room=room,
            student=student,
            bed_number=bed_number,
            allocated_date=_parse_date(request.data.get("allocatedDate")) or timezone.localdate(),
            monthly_fee_override=fee_override,
            notes=(request.data.get("notes") or "").strip(),
            is_active=True,
        )

    log_audit(
        request,
        "hostel.room_allocated",
        "RoomAllocation",
        str(alloc.id),
        {"student": student.student_id, "room": room.room_number, "bed": bed_number},
    )
    alloc = RoomAllocation.objects.select_related("room__hostel", "student__user").get(pk=alloc.pk)
    return ok(_serialize_allocation(alloc), message="Student allocated to room.", status_code=201)


@api_view(["PUT", "PATCH", "DELETE"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES)])
def allocation_detail_view(request, pk):
    school = _school(request)
    a = RoomAllocation.objects.select_related("room__hostel", "student__user").filter(id=pk, school=school).first()
    if not a:
        return fail("Allocation not found", 404)

    if request.method == "DELETE":
        a.is_active = False
        a.vacated_date = timezone.localdate()
        a.save(update_fields=["is_active", "vacated_date"])
        log_audit(request, "hostel.room_vacated", "RoomAllocation", str(pk), {"room": a.room.room_number})
        return ok(message="Allocation vacated")

    with transaction.atomic():
        target_room = a.room
        if "roomId" in request.data and request.data["roomId"] and str(request.data["roomId"]) != str(a.room_id):
            new_room = HostelRoom.objects.select_for_update().filter(id=request.data["roomId"], school=school).first()
            if not new_room:
                return fail("Target room not found.", 404)
            if new_room.status == "maintenance":
                return fail("Target room is under maintenance.", 400)
            occ = RoomAllocation.objects.filter(room=new_room, is_active=True).exclude(id=a.id).count()
            if occ >= new_room.capacity:
                return fail(f"Room {new_room.room_number} is already at full capacity.", 400)
            target_room = new_room
            a.room = new_room

        if "bedNumber" in request.data:
            new_bed = (request.data.get("bedNumber") or "").strip()
            if new_bed:
                conflict = (
                    RoomAllocation.objects.filter(room=target_room, is_active=True, bed_number__iexact=new_bed)
                    .exclude(id=a.id)
                    .exists()
                )
                if conflict:
                    return fail(f"Bed '{new_bed}' is already occupied in Room {target_room.room_number}.", 400)
                a.bed_number = new_bed

        if "monthlyFeeOverride" in request.data:
            raw_ov = request.data.get("monthlyFeeOverride")
            a.monthly_fee_override = Decimal(str(raw_ov)) if raw_ov not in (None, "") else None
        if "notes" in request.data and request.data["notes"] is not None:
            a.notes = str(request.data["notes"]).strip()
        a.save()

    a = RoomAllocation.objects.select_related("room__hostel", "student__user").get(pk=a.pk)
    log_audit(request, "hostel.allocation_updated", "RoomAllocation", str(a.id))
    return ok(_serialize_allocation(a), message="Allocation updated.")


# ── HM-04: HOSTEL FEE MANAGEMENT ─────────────────────────────────────────
@api_view(["GET"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES, "accountant")])
def hostel_fees_view(request):
    school = _school(request)
    qs = (
        FeePayment.objects.filter(school=school, title__istartswith="Hostel Fee")
        .select_related("student__user")
        .order_by("-created_at")
    )
    if request.query_params.get("status"):
        qs = qs.filter(status=request.query_params["status"])

    records = list(qs[:300])
    total_billed = sum(float(f.amount or 0) for f in records)
    total_collected = sum(float(f.paid_amount or 0) for f in records)
    active_allocs = list(RoomAllocation.objects.filter(school=school, is_active=True).select_related("room"))
    projected = sum(
        float(a.monthly_fee_override if a.monthly_fee_override is not None else a.room.monthly_fee)
        for a in active_allocs
    )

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
            "activeResidents": len(active_allocs),
            "projectedMonthlyRevenue": projected,
        },
    )


@api_view(["POST"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES, "accountant")])
def sync_hostel_fees_view(request):
    school = _school(request)
    billing_month = (request.data.get("billingMonth") or "").strip()
    due_date = _parse_date(request.data.get("dueDate")) or timezone.localdate()
    hostel_id = request.data.get("hostelId")

    qs = RoomAllocation.objects.filter(school=school, is_active=True).select_related("room__hostel", "student")
    if hostel_id:
        qs = qs.filter(room__hostel_id=hostel_id)

    created = 0
    for alloc in qs:
        fee = alloc.monthly_fee_override if alloc.monthly_fee_override is not None else alloc.room.monthly_fee
        if not fee or float(fee) <= 0:
            continue
        suffix = f" [{billing_month}]" if billing_month else ""
        title = f"Hostel Fee - {alloc.room.hostel.name} (Room {alloc.room.room_number}){suffix}"
        if not FeePayment.objects.filter(
            school=school, student=alloc.student, title=title, status__in=["pending", "partial", "overdue", "paid"]
        ).exists():
            FeePayment.objects.create(
                school=school,
                student=alloc.student,
                title=title,
                amount=fee,
                paid_amount=0,
                due_date=due_date,
                status="pending",
            )
            created += 1
    log_audit(request, "hostel.fees_synced", "FeePayment", "", {"synced": created, "billingMonth": billing_month})
    return ok({"synced": created}, message=f"Synced {created} hostel fee invoice(s).")


@api_view(["POST"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES, "accountant")])
def collect_hostel_fee_view(request, pk):
    school = _school(request)
    fp = FeePayment.objects.select_related("student__user").filter(id=pk, school=school).first()
    if not fp:
        return fail("Hostel fee invoice not found.", 404)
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
    log_audit(request, "hostel.fee_collected", "FeePayment", str(fp.id), {"paidAmount": float(pay_amt), "status": fp.status})
    return ok(
        {"_id": str(fp.id), "status": fp.status, "paidAmount": float(fp.paid_amount), "receiptNo": fp.receipt_no or ""},
        message="Hostel fee payment recorded.",
    )


# ── HM-05: HOSTEL OCCUPANCY & ALLOCATION REPORTS ─────────────────────────
def _build_hostel_report_data(school) -> dict:
    hostels = list(Hostel.objects.filter(school=school).prefetch_related("rooms__allocations__student__user"))
    total_rooms = 0
    total_cap = 0
    total_occ = 0
    projected_rev = 0.0
    by_hostel = []
    room_breakdown = []

    for h in hostels:
        rooms = list(h.rooms.all())
        h_cap = sum(rm.capacity for rm in rooms)
        h_occ = 0
        for rm in rooms:
            active_al = [a for a in rm.allocations.all() if a.is_active]
            occ = len(active_al)
            h_occ += occ
            for a in active_al:
                eff = float(a.monthly_fee_override if a.monthly_fee_override is not None else rm.monthly_fee)
                projected_rev += eff
            room_breakdown.append({
                "roomId": str(rm.id),
                "hostelName": h.name,
                "hostelType": h.hostel_type,
                "roomNumber": rm.room_number,
                "floor": rm.floor,
                "roomType": rm.room_type,
                "capacity": rm.capacity,
                "occupied": occ,
                "vacant": max(0, rm.capacity - occ),
                "monthlyFee": float(rm.monthly_fee),
                "status": rm.status,
                "residents": [
                    {
                        "studentName": a.student.user.name if (a.student and a.student.user) else "",
                        "studentCode": a.student.student_id if a.student else "",
                        "bedNumber": a.bed_number,
                    }
                    for a in active_al
                ],
            })

        total_rooms += len(rooms)
        total_cap += h_cap
        total_occ += h_occ
        by_hostel.append({
            "hostelId": str(h.id),
            "name": h.name,
            "hostelType": h.hostel_type,
            "wardenName": h.warden_name,
            "rooms": len(rooms),
            "capacity": h_cap,
            "occupied": h_occ,
            "vacant": max(0, h_cap - h_occ),
            "occupancyRate": round((h_occ / h_cap) * 100, 1) if h_cap > 0 else 0.0,
        })

    fee_qs = list(FeePayment.objects.filter(school=school, title__istartswith="Hostel Fee"))
    fee_billed = sum(float(f.amount or 0) for f in fee_qs)
    fee_collected = sum(float(f.paid_amount or 0) for f in fee_qs)

    allocs_qs = RoomAllocation.objects.filter(school=school).select_related("room__hostel", "student__user")[:200]
    allocations = [_serialize_allocation(a) for a in allocs_qs]

    return {
        "totalHostels": len(hostels),
        "totalRooms": total_rooms,
        "totalCapacity": total_cap,
        "totalOccupied": total_occ,
        "vacantBeds": max(0, total_cap - total_occ),
        "occupancyRate": round((total_occ / total_cap) * 100, 1) if total_cap > 0 else 0.0,
        "projectedMonthlyRevenue": projected_rev,
        "feeBilled": fee_billed,
        "feeCollected": fee_collected,
        "feePending": max(0.0, fee_billed - fee_collected),
        "byHostel": by_hostel,
        "roomBreakdown": room_breakdown,
        "allocations": allocations,
    }


@api_view(["GET"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES, "accountant", "teacher")])
def hostel_reports_view(request):
    school = _school(request)
    return ok(_build_hostel_report_data(school))


class HostelReportsExportView(APIView):
    permission_classes = [IsAuthenticated, is_role(*ADMIN_ROLES, "accountant")]

    def perform_content_negotiation(self, request, force=False):
        return (JSONRenderer(), "application/json")

    def get(self, request):
        school = _school(request)
        fmt = (
            request.GET.get("exportFormat")
            or request.GET.get("format")
            or "csv"
        ).strip().lower()
        report = _build_hostel_report_data(school)

        headers = ["Hostel", "Type", "Room #", "Floor", "Capacity", "Occupied", "Vacant", "Monthly Fee", "Residents"]
        rows = []
        for rm in report["roomBreakdown"]:
            res_str = "; ".join(f"{r['studentName']} ({r['bedNumber'] or '-'})" for r in rm["residents"])
            rows.append([
                rm["hostelName"],
                rm["hostelType"],
                rm["roomNumber"],
                rm["floor"],
                rm["capacity"],
                rm["occupied"],
                rm["vacant"],
                rm["monthlyFee"],
                res_str,
            ])

        if fmt == "xlsx":
            try:
                import openpyxl

                wb = openpyxl.Workbook()
                ws1 = wb.active
                ws1.title = "Room Occupancy"
                ws1.append(headers)
                for r in rows:
                    ws1.append(r)

                ws2 = wb.create_sheet("Allocations")
                ws2.append(["Student ID", "Student Name", "Class", "Hostel", "Room", "Bed", "Fee", "Allocated Date", "Vacated Date", "Status"])
                for a in report["allocations"]:
                    ws2.append([
                        a["studentCode"],
                        a["studentName"],
                        f"{a['className']}-{a['section']}".strip("-"),
                        a["hostelName"],
                        a["roomNumber"],
                        a["bedNumber"],
                        a["monthlyFee"],
                        a["allocatedDate"] or "",
                        a["vacatedDate"] or "",
                        "Active" if a["isActive"] else "Vacated",
                    ])

                out = io.BytesIO()
                wb.save(out)
                out.seek(0)
                resp = HttpResponse(
                    out.getvalue(),
                    content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                )
                resp["Content-Disposition"] = 'attachment; filename="hostel_occupancy_report.xlsx"'
                return resp
            except ImportError:
                pass

        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(headers)
        writer.writerows(rows)
        resp = HttpResponse(out.getvalue(), content_type="text/csv")
        resp["Content-Disposition"] = 'attachment; filename="hostel_occupancy_report.csv"'
        return resp


hostel_reports_export_view = HostelReportsExportView.as_view()
