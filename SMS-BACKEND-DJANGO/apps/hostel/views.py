from decimal import Decimal
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated

from core.permissions import is_role
from core.responses import fail, ok

from .models import Hostel, HostelRoom, RoomAllocation

ADMIN_ROLES = ("admin", "schooladmin", "school_admin", "platformadmin")


def _school(request):
    return getattr(request, "school", None) or request.user.school


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES, "teacher")])
def hostels_view(request):
    school = _school(request)
    if request.method == "GET":
        return ok([
            {"_id": str(h.id), "name": h.name, "hostelType": h.hostel_type, "wardenName": h.warden_name, "address": h.address}
            for h in Hostel.objects.filter(school=school)
        ])
    name = (request.data.get("name") or "").strip()
    if not name:
        return fail("Hostel name is required")
    h, created = Hostel.objects.get_or_create(
        school=school,
        name=name,
        defaults={
            "hostel_type": request.data.get("hostelType") or "coed",
            "warden_name": request.data.get("wardenName") or "",
            "address": request.data.get("address") or "",
        },
    )
    return ok({"_id": str(h.id), "name": h.name, "hostelType": h.hostel_type, "wardenName": h.warden_name}, status_code=201 if created else 200)


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES, "teacher")])
def rooms_view(request):
    school = _school(request)
    if request.method == "GET":
        qs = HostelRoom.objects.filter(school=school).select_related("hostel")
        return ok([
            {
                "_id": str(r.id),
                "hostelId": str(r.hostel_id),
                "hostelName": r.hostel.name,
                "roomNumber": r.room_number,
                "capacity": r.capacity,
                "monthlyFee": float(r.monthly_fee),
                "occupied": r.allocations.filter(is_active=True).count(),
            }
            for r in qs
        ])
    hostel_id = request.data.get("hostelId")
    room_number = (request.data.get("roomNumber") or "").strip()
    if not hostel_id or not room_number:
        return fail("hostelId and roomNumber are required")
    r = HostelRoom.objects.create(
        school=school,
        hostel_id=hostel_id,
        room_number=room_number,
        capacity=int(request.data.get("capacity") or 2),
        monthly_fee=Decimal(str(request.data.get("monthlyFee") or 0)),
    )
    return ok({"_id": str(r.id), "roomNumber": r.room_number, "capacity": r.capacity, "monthlyFee": float(r.monthly_fee)}, status_code=201)


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES)])
def allocations_view(request):
    school = _school(request)
    if request.method == "GET":
        qs = RoomAllocation.objects.filter(school=school, is_active=True).select_related("room", "room__hostel", "student", "student__user")
        return ok([
            {
                "_id": str(a.id),
                "roomId": str(a.room_id),
                "roomNumber": a.room.room_number,
                "hostelName": a.room.hostel.name,
                "studentId": str(a.student_id),
                "studentName": a.student.user.name if a.student.user else a.student.student_id,
                "bedNumber": a.bed_number,
            }
            for a in qs
        ])
    room_id = request.data.get("roomId")
    student_id = request.data.get("studentId")
    if not room_id or not student_id:
        return fail("roomId and studentId are required")
    a = RoomAllocation.objects.create(
        school=school,
        room_id=room_id,
        student_id=student_id,
        bed_number=request.data.get("bedNumber") or "",
    )
    return ok({"_id": str(a.id), "roomId": str(a.room_id), "studentId": str(a.student_id)}, status_code=201)


@api_view(["DELETE"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES)])
def allocation_detail_view(request, pk):
    a = RoomAllocation.objects.filter(id=pk, school=_school(request)).first()
    if not a:
        return fail("Allocation not found", 404)
    a.is_active = False
    a.save()
    return ok(message="Allocation vacated")


@api_view(["POST"])
@permission_classes([IsAuthenticated, is_role("admin", "schooladmin", "school_admin", "accountant")])
def sync_hostel_fees_view(request):
    from django.utils import timezone
    from apps.fees.models import FeePayment

    school = getattr(request, "school", None) or request.user.school
    created = 0
    for alloc in RoomAllocation.objects.filter(school=school, status="active").select_related("room__hostel", "student"):
        fee = alloc.room.monthly_fee
        if not fee or float(fee) <= 0:
            continue
        title = f"Hostel Fee - {alloc.room.hostel.name} (Room {alloc.room.room_number})"
        if not FeePayment.objects.filter(school=school, student=alloc.student, title=title, status__in=["pending", "overdue", "paid"]).exists():
            FeePayment.objects.create(
                school=school,
                student=alloc.student,
                title=title,
                amount=fee,
                paid_amount=0,
                due_date=timezone.localdate(),
                status="pending",
            )
            created += 1
    return ok({"synced": created}, message=f"Synced {created} hostel fee invoice(s).")


@api_view(["GET"])
@permission_classes([IsAuthenticated, is_role("admin", "schooladmin", "school_admin", "accountant")])
def hostel_reports_view(request):
    school = getattr(request, "school", None) or request.user.school
    rooms = list(HostelRoom.objects.filter(school=school).select_related("hostel"))
    total_cap = sum(r.capacity for r in rooms)
    total_occ = sum(r.occupied for r in rooms)
    return ok({
        "totalRooms": len(rooms),
        "totalCapacity": total_cap,
        "totalOccupied": total_occ,
        "vacantBeds": max(0, total_cap - total_occ),
        "occupancyRate": round((total_occ / total_cap) * 100, 1) if total_cap > 0 else 0,
    })
