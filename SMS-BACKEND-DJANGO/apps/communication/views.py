import calendar
from datetime import datetime, timezone as dt_tz
from django.db.models import F, Q
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView
from apps.communication.models import Event, Notice
from core.permissions import has_teacher_perm, is_role
from core.responses import fail, ok


def _parse_dt(val, end_of_day: bool = False) -> datetime:
    if isinstance(val, datetime):
        return val
    s = str(val).strip()
    if len(s) == 10:
        suffix = "T23:59:59+00:00" if end_of_day else "T00:00:00+00:00"
        return datetime.fromisoformat(s + suffix)
    dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=dt_tz.utc)
    return dt


def _serialize_notice(n: Notice) -> dict:
    pb = {"_id": str(n.posted_by_id), "name": n.posted_by.name} if n.posted_by else None
    return {
        "_id": str(n.id),
        "id": str(n.id),
        "school": str(n.school_id),
        "title": n.title,
        "content": n.content,
        "category": n.category,
        "targetRoles": n.target_roles or ["all"],
        "targetClass": n.target_class,
        "postedBy": pb,
        "isUrgent": n.is_urgent,
        "isPinned": n.is_pinned,
        "expiryDate": n.expiry_date.isoformat() if n.expiry_date else None,
        "views": n.views,
        "createdAt": n.created_at.isoformat() if n.created_at else None,
    }


def _serialize_event(e: Event) -> dict:
    return {
        "_id": str(e.id),
        "id": str(e.id),
        "school": str(e.school_id),
        "title": e.title,
        "description": e.description,
        "startDate": e.start_date.isoformat(),
        "endDate": e.end_date.isoformat(),
        "eventType": e.event_type,
        "targetClass": e.target_class,
        "venue": e.venue,
        "createdBy": str(e.created_by_id) if e.created_by_id else None,
        "isPublic": e.is_public,
        "color": e.color,
        "createdAt": e.created_at.isoformat() if e.created_at else None,
    }


class NoticeListCreateView(APIView):
    def get_permissions(self):
        if self.request.method == "POST":
            return [is_role("schooladmin", "teacher")(), has_teacher_perm("canPostNotice")()]
        return [IsAuthenticated()]

    def get(self, request):
        now = timezone.now()
        qs = Notice.objects.filter(school=request.school).filter(
            Q(expiry_date__isnull=True) | Q(expiry_date__gte=now)
        )
        if request.query_params.get("category"):
            qs = qs.filter(category=request.query_params["category"])
        if request.query_params.get("isUrgent") is not None:
            qs = qs.filter(is_urgent=(request.query_params["isUrgent"].lower() == "true"))

        notices = list(qs.select_related("posted_by").order_by("-is_pinned", "-is_urgent", "-created_at"))
        role = request.user.role
        if role == "student":
            stu_cls = request.user.student_profile.class_name
            notices = [
                n
                for n in notices
                if "all" in (n.target_roles or [])
                or "student" in (n.target_roles or [])
                or (stu_cls and n.target_class == stu_cls)
            ]
        elif role in ("teacher", "parent"):
            notices = [
                n for n in notices if "all" in (n.target_roles or []) or role in (n.target_roles or [])
            ]

        return ok(data=[_serialize_notice(n) for n in notices])

    def post(self, request):
        notice = Notice.objects.create(
            school=request.school,
            title=request.data.get("title") or "",
            content=request.data.get("content") or "",
            category=request.data.get("category") or "general",
            target_roles=request.data.get("targetRoles") or ["all"],
            target_class=request.data.get("targetClass") or "",
            posted_by=request.user,
            is_urgent=bool(request.data.get("isUrgent", False)),
            is_pinned=bool(request.data.get("isPinned", False)),
            expiry_date=_parse_dt(request.data["expiryDate"]) if request.data.get("expiryDate") else None,
        )
        send_email = bool(request.data.get("sendEmail"))
        send_sms = bool(request.data.get("sendSms"))
        if send_email or send_sms:
            from apps.accounts.models import User
            from apps.communication.views_notifications import _send_email_via_provider, _send_sms_via_provider

            roles = notice.target_roles or ["all"]
            u_qs = User.objects.filter(school=request.school, is_active=True)
            if "all" not in roles:
                u_qs = u_qs.filter(role__in=roles)
            if notice.target_class:
                u_qs = u_qs.filter(
                    Q(student_profile__class_name=notice.target_class)
                    | Q(parent_profile__students__class_name=notice.target_class)
                ).distinct()
            for u in u_qs[:300]:
                if send_email and u.email:
                    _send_email_via_provider(request.school, u.email, notice.title, notice.content, explicit=True, actor=request.user)
                if send_sms and u.phone:
                    _send_sms_via_provider(request.school, u.phone, f"{notice.title}: {notice.content}", explicit=True, actor=request.user)

        return ok(data=_serialize_notice(notice), message="Notice posted.", status_code=201)


class NoticeDetailView(APIView):
    def get_permissions(self):
        if self.request.method in ("PUT", "DELETE"):
            return [is_role("schooladmin", "teacher")()]
        return [IsAuthenticated()]

    def get(self, request, pk):
        notice = Notice.objects.select_related("posted_by").filter(id=pk, school=request.school).first()
        if not notice:
            return fail("Notice not found.", 404)
        Notice.objects.filter(pk=notice.pk).update(views=F("views") + 1)
        notice.views += 1
        return ok(data=_serialize_notice(notice))

    def put(self, request, pk):
        notice = Notice.objects.select_related("posted_by").filter(id=pk, school=request.school).first()
        if not notice:
            return fail("Notice not found.", 404)
        for body_key, field in [
            ("title", "title"),
            ("content", "content"),
            ("category", "category"),
            ("targetRoles", "target_roles"),
            ("targetClass", "target_class"),
            ("isUrgent", "is_urgent"),
            ("isPinned", "is_pinned"),
        ]:
            if body_key in request.data and request.data[body_key] is not None:
                setattr(notice, field, request.data[body_key])
        if "expiryDate" in request.data:
            notice.expiry_date = _parse_dt(request.data["expiryDate"]) if request.data["expiryDate"] else None
        notice.save()
        return ok(data=_serialize_notice(notice), message="Notice updated.")

    def delete(self, request, pk):
        notice = Notice.objects.filter(id=pk, school=request.school).first()
        if not notice:
            return fail("Notice not found.", 404)
        notice.delete()
        return ok(message="Notice deleted.")


# ── EVENTS ───────────────────────────────────────────────────────────────
class EventListCreateView(APIView):
    def get_permissions(self):
        if self.request.method == "POST":
            return [is_role("schooladmin")()]
        return [IsAuthenticated()]

    def get(self, request):
        qs = Event.objects.filter(school=request.school, is_public=True).order_by("start_date")
        if request.query_params.get("eventType"):
            qs = qs.filter(event_type=request.query_params["eventType"])
        month = request.query_params.get("month")
        year = request.query_params.get("year")
        if month and year:
            m, y = int(month), int(year)
            last_day = calendar.monthrange(y, m)[1]
            start = datetime(y, m, 1, tzinfo=dt_tz.utc)
            end = datetime(y, m, last_day, 23, 59, 59, tzinfo=dt_tz.utc)
            qs = qs.filter(start_date__gte=start, start_date__lte=end)
        return ok(data=[_serialize_event(e) for e in qs])

    def post(self, request):
        ev = Event.objects.create(
            school=request.school,
            created_by=request.user,
            title=request.data.get("title") or "",
            description=request.data.get("description") or "",
            start_date=_parse_dt(request.data.get("startDate")),
            end_date=_parse_dt(request.data.get("endDate"), end_of_day=True),
            event_type=request.data.get("eventType") or "other",
            target_class=request.data.get("targetClass") or "all",
            venue=request.data.get("venue") or "",
            is_public=request.data.get("isPublic", True) is not False,
            color=request.data.get("color") or "#4F46E5",
        )
        return ok(data=_serialize_event(ev), message="Event created.", status_code=201)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def get_upcoming_events(request):
    events = Event.objects.filter(
        school=request.school, start_date__gte=timezone.now(), is_public=True
    ).order_by("start_date")[:5]
    return ok(data=[_serialize_event(e) for e in events])


@api_view(["DELETE"])
@permission_classes([is_role("schooladmin")])
def delete_event(request, pk):
    Event.objects.filter(id=pk, school=request.school).delete()
    return ok(message="Event deleted.")
