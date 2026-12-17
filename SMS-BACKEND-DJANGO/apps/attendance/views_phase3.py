from datetime import date
from django.db import transaction
from rest_framework.decorators import api_view, permission_classes
from apps.accounts.models import User
from apps.attendance.models import StaffAttendance
from core.permissions import is_role
from core.responses import fail, ok


@api_view(["GET", "POST"])
@permission_classes([is_role("schooladmin")])
def staff_attendance(request):
    if request.method == "GET":
        raw_date = request.query_params.get("date")
        att_date = date.fromisoformat(raw_date[:10]) if raw_date else date.today()
        staff_users = list(
            User.objects.filter(
                school=request.school,
                role__in=["teacher", "accountant", "receptionist", "librarian"],
                is_active=True,
            ).order_by("name")
        )
        existing = {
            str(sa.staff_id): sa
            for sa in StaffAttendance.objects.filter(school=request.school, date=att_date)
        }
        data = [
            {
                "staffId": str(u.id),
                "name": u.name,
                "role": u.role,
                "status": existing[str(u.id)].status if str(u.id) in existing else None,
                "remarks": existing[str(u.id)].remarks if str(u.id) in existing else "",
            }
            for u in staff_users
        ]
        return ok(data=data, date=att_date.isoformat())

    raw_date = request.data.get("date")
    records = request.data.get("records") or []
    if not raw_date or not records:
        return fail("date and records[] required.", 400)
    att_date = date.fromisoformat(str(raw_date)[:10])

    with transaction.atomic():
        for rec in records:
            StaffAttendance.objects.update_or_create(
                school=request.school,
                staff_id=rec["staffId"],
                date=att_date,
                defaults={
                    "status": rec.get("status", "present"),
                    "remarks": rec.get("remarks", ""),
                    "marked_by": request.user,
                },
            )
    return ok(message=f"Staff attendance saved for {len(records)} staff.")
