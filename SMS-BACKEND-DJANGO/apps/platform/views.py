from datetime import date, timedelta
from decimal import Decimal
from django.db import transaction
from django.db.models import Count, Sum
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.views import APIView
from apps.accounts.models import School, SchoolSettings, StudentProfile, TeacherProfile, User
from apps.platform.models import (
    PlatformAnnouncement,
    SchoolTemplate,
    SubscriptionPlan,
    SupportTicket,
    TenantCustomization,
    TenantSubscription,
)
from apps.platform.services import provision_school_from_template
from core.limits import get_school_usage_summary
from core.permissions import is_role
from core.responses import fail, ok
from core.sequences import generate_school_code


def _serialize_plan(p: SubscriptionPlan) -> dict:
    return {
        "_id": str(p.id),
        "id": str(p.id),
        "name": p.name,
        "code": p.code,
        "priceMonthly": float(p.price_monthly),
        "priceYearly": float(p.price_yearly),
        "maxStudents": p.max_students,
        "maxStaff": p.max_staff,
        "maxStorageMb": p.max_storage_mb,
        "includedModules": p.included_modules or [],
        "isActive": p.is_active,
    }


def _serialize_tenant(s: School) -> dict:
    sub = getattr(s, "subscription", None)
    usage = get_school_usage_summary(s)
    return {
        "_id": str(s.id),
        "id": str(s.id),
        "schoolName": s.school_name,
        "schoolCode": s.school_code,
        "schoolEmail": s.school_email,
        "schoolPhone": s.school_phone,
        "schoolAddress": s.school_address,
        "subdomain": s.subdomain,
        "customDomain": s.custom_domain,
        "status": s.status,
        "isVerified": s.is_verified,
        "usage": usage,
        "subscription": (
            {
                "_id": str(sub.id),
                "planId": str(sub.plan_id),
                "planName": sub.plan.name,
                "status": sub.status,
                "startsAt": sub.starts_at.isoformat(),
                "endsAt": sub.ends_at.isoformat() if sub.ends_at else None,
            }
            if sub
            else None
        ),
        "createdAt": s.created_at.isoformat() if s.created_at else None,
    }


def _serialize_template(t: SchoolTemplate) -> dict:
    return {
        "_id": str(t.id),
        "id": str(t.id),
        "name": t.name,
        "description": t.description,
        "defaultClasses": t.default_classes or [],
        "defaultSubjects": t.default_subjects or [],
        "defaultPeriods": t.default_periods or [],
        "defaultGrading": t.default_grading,
        "isActive": t.is_active,
    }


def _serialize_ticket(tk: SupportTicket) -> dict:
    return {
        "_id": str(tk.id),
        "id": str(tk.id),
        "school": str(tk.school_id),
        "schoolName": tk.school.school_name if tk.school else "",
        "createdBy": tk.created_by.name if tk.created_by else "",
        "subject": tk.subject,
        "message": tk.message,
        "priority": tk.priority,
        "status": tk.status,
        "adminReply": tk.admin_reply,
        "createdAt": tk.created_at.isoformat() if tk.created_at else None,
    }


# ── PLATFORM DASHBOARD & REPORTS ─────────────────────────────────────────
@api_view(["GET"])
@permission_classes([is_role("platformadmin")])
def platform_dashboard(request):
    total_schools = School.objects.count()
    active_schools = School.objects.filter(status="active").count()
    pending_schools = School.objects.filter(status="pending_review").count()
    suspended_schools = School.objects.filter(status="suspended").count()
    total_users = User.objects.exclude(role="platformadmin").count()
    total_students = StudentProfile.objects.count()
    open_tickets = SupportTicket.objects.filter(status__in=["open", "in_progress"]).count()

    active_subs = TenantSubscription.objects.filter(status__in=["active", "trial"]).select_related("plan")
    mrr = sum(float(sub.plan.price_monthly) for sub in active_subs if sub.status == "active")

    plan_dist = list(
        TenantSubscription.objects.values("plan__name").annotate(count=Count("id")).order_by("-count")
    )

    return ok(
        data={
            "stats": {
                "totalSchools": total_schools,
                "activeSchools": active_schools,
                "pendingSchools": pending_schools,
                "suspendedSchools": suspended_schools,
                "totalUsers": total_users,
                "totalStudents": total_students,
                "openTickets": open_tickets,
                "mrr": mrr,
            },
            "planDistribution": [{"plan": r["plan__name"], "count": r["count"]} for r in plan_dist],
        }
    )


# ── TENANTS CRUD & STATUS ────────────────────────────────────────────────
class TenantListCreateView(APIView):
    permission_classes = [is_role("platformadmin")]

    def get(self, request):
        qs = School.objects.select_related("subscription__plan").order_by("-created_at")
        if request.query_params.get("status"):
            qs = qs.filter(status=request.query_params["status"])
        return ok(data=[_serialize_tenant(s) for s in qs])

    def post(self, request):
        school_name = (request.data.get("schoolName") or "").strip()
        admin_name = (request.data.get("adminName") or "School Admin").strip()
        admin_email = (request.data.get("adminEmail") or "").strip().lower()
        password = request.data.get("password") or "admin123"
        if not school_name or not admin_email:
            return fail("schoolName and adminEmail are required.", 400)
        if User.objects.filter(email=admin_email, role="schooladmin").exists():
            return fail("Admin email already exists.", 400)

        with transaction.atomic():
            school = School.objects.create(
                school_name=school_name,
                school_code=generate_school_code(),
                school_email=request.data.get("schoolEmail") or admin_email,
                school_phone=request.data.get("schoolPhone") or "",
                school_address=request.data.get("schoolAddress") or "",
                subdomain=request.data.get("subdomain") or None,
                status="active",
                is_verified=True,
            )
            SchoolSettings.objects.create(school=school)
            User.objects.create_user(
                id=school.id,
                email=admin_email,
                password=password,
                name=admin_name,
                role="schooladmin",
                school=school,
                is_verified=True,
            )
        return ok(data=_serialize_tenant(school), message="School tenant created.", status_code=201)


class TenantDetailView(APIView):
    permission_classes = [is_role("platformadmin")]

    def get(self, request, pk):
        school = School.objects.select_related("subscription__plan").filter(id=pk).first()
        if not school:
            return fail("Tenant not found.", 404)
        return ok(data=_serialize_tenant(school))

    def put(self, request, pk):
        school = School.objects.filter(id=pk).first()
        if not school:
            return fail("Tenant not found.", 404)
        for body_key, field in [
            ("schoolName", "school_name"),
            ("schoolEmail", "school_email"),
            ("schoolPhone", "school_phone"),
            ("schoolAddress", "school_address"),
            ("subdomain", "subdomain"),
            ("customDomain", "custom_domain"),
        ]:
            if body_key in request.data:
                setattr(school, field, request.data[body_key] or None if "domain" in field else (request.data[body_key] or ""))
        school.save()
        return ok(data=_serialize_tenant(school), message="Tenant updated.")


@api_view(["PATCH"])
@permission_classes([is_role("platformadmin")])
def update_tenant_status(request, pk):
    school = School.objects.filter(id=pk).first()
    if not school:
        return fail("Tenant not found.", 404)
    new_status = request.data.get("status")
    if new_status not in ("pending_review", "active", "suspended", "deactivated"):
        return fail("Invalid status.", 400)
    school.status = new_status
    school.save(update_fields=["status"])
    return ok(data=_serialize_tenant(school), message=f"Tenant status updated to {new_status}.")


@api_view(["GET"])
@permission_classes([is_role("platformadmin")])
def get_tenant_usage(request, pk):
    school = School.objects.select_related("subscription__plan").filter(id=pk).first()
    if not school:
        return fail("Tenant not found.", 404)
    students = StudentProfile.objects.filter(school=school).count()
    staff = TeacherProfile.objects.filter(school=school).count()
    sub = getattr(school, "subscription", None)
    return ok(
        data={
            "students": students,
            "staff": staff,
            "maxStudents": sub.plan.max_students if sub else None,
            "maxStaff": sub.plan.max_staff if sub else None,
            "maxStorageMb": sub.plan.max_storage_mb if sub else None,
        }
    )


# ── REGISTRATION APPROVAL QUEUE ──────────────────────────────────────────
@api_view(["GET"])
@permission_classes([is_role("platformadmin")])
def list_registration_requests(request):
    schools = School.objects.filter(status="pending_review").order_by("-created_at")
    return ok(data=[_serialize_tenant(s) for s in schools])


@api_view(["POST"])
@permission_classes([is_role("platformadmin")])
def approve_registration(request, pk):
    school = School.objects.filter(id=pk).first()
    if not school:
        return fail("Tenant not found.", 404)
    school.status = "active"
    school.is_verified = True
    school.save(update_fields=["status", "is_verified"])
    User.objects.filter(school=school, role="schooladmin").update(is_verified=True)
    return ok(data=_serialize_tenant(school), message="School approved and activated.")


@api_view(["POST"])
@permission_classes([is_role("platformadmin")])
def reject_registration(request, pk):
    school = School.objects.filter(id=pk).first()
    if not school:
        return fail("Tenant not found.", 404)
    school.status = "deactivated"
    school.save(update_fields=["status"])
    return ok(data=_serialize_tenant(school), message="School registration rejected.")


# ── SUBSCRIPTION PLANS & ASSIGNMENT ──────────────────────────────────────
class PlanListCreateView(APIView):
    permission_classes = [is_role("platformadmin")]

    def get(self, request):
        plans = SubscriptionPlan.objects.all().order_by("price_monthly")
        return ok(data=[_serialize_plan(p) for p in plans])

    def post(self, request):
        name = (request.data.get("name") or "").strip()
        code = (request.data.get("code") or "").strip().upper()
        if not name or not code:
            return fail("name and code are required.", 400)
        if SubscriptionPlan.objects.filter(code=code).exists():
            return fail("Plan code already exists.", 400)
        p = SubscriptionPlan.objects.create(
            name=name,
            code=code,
            price_monthly=Decimal(str(request.data.get("priceMonthly") or 0)),
            price_yearly=Decimal(str(request.data.get("priceYearly") or 0)),
            max_students=int(request.data.get("maxStudents") or 500),
            max_staff=int(request.data.get("maxStaff") or 50),
            max_storage_mb=int(request.data.get("maxStorageMb") or 1024),
            included_modules=request.data.get("includedModules") or [],
        )
        return ok(data=_serialize_plan(p), message="Plan created.", status_code=201)


class PlanDetailView(APIView):
    permission_classes = [is_role("platformadmin")]

    def put(self, request, pk):
        p = SubscriptionPlan.objects.filter(id=pk).first()
        if not p:
            return fail("Plan not found.", 404)
        for body_key, field in [("name", "name"), ("isActive", "is_active"), ("includedModules", "included_modules")]:
            if body_key in request.data and request.data[body_key] is not None:
                setattr(p, field, request.data[body_key])
        if "priceMonthly" in request.data:
            p.price_monthly = Decimal(str(request.data["priceMonthly"]))
        if "priceYearly" in request.data:
            p.price_yearly = Decimal(str(request.data["priceYearly"]))
        if "maxStudents" in request.data:
            p.max_students = int(request.data["maxStudents"])
        if "maxStaff" in request.data:
            p.max_staff = int(request.data["maxStaff"])
        p.save()
        return ok(data=_serialize_plan(p), message="Plan updated.")

    def delete(self, request, pk):
        p = SubscriptionPlan.objects.filter(id=pk).first()
        if not p:
            return fail("Plan not found.", 404)
        p.delete()
        return ok(message="Plan deleted.")


@api_view(["POST"])
@permission_classes([is_role("platformadmin")])
def assign_plan_to_tenant(request, pk):
    school = School.objects.filter(id=pk).first()
    plan = SubscriptionPlan.objects.filter(id=request.data.get("planId")).first()
    if not school or not plan:
        return fail("Tenant or plan not found.", 404)

    today = timezone.localdate()
    sub, _ = TenantSubscription.objects.update_or_create(
        school=school,
        defaults={
            "plan": plan,
            "status": request.data.get("status") or "active",
            "starts_at": today,
            "ends_at": today + timedelta(days=365),
        },
    )
    if plan.included_modules:
        st, _ = SchoolSettings.objects.get_or_create(school=school)
        mods = dict(st.enabled_modules or {})
        for k in list(mods.keys()):
            mods[k] = k in plan.included_modules
        st.enabled_modules = mods
        st.save(update_fields=["enabled_modules"])

    return ok(data=_serialize_tenant(school), message=f"Assigned {plan.name} to {school.school_name}.")


# ── TEMPLATES, CUSTOMIZATIONS, ANNOUNCEMENTS, TICKETS ────────────────────
class TemplateListCreateView(APIView):
    permission_classes = [is_role("platformadmin")]

    def get(self, request):
        return ok(data=[_serialize_template(t) for t in SchoolTemplate.objects.all().order_by("name")])

    def post(self, request):
        name = (request.data.get("name") or "").strip()
        if not name:
            return fail("Template name required.", 400)
        t = SchoolTemplate.objects.create(
            name=name,
            description=request.data.get("description") or "",
            default_classes=request.data.get("defaultClasses") or [],
            default_subjects=request.data.get("defaultSubjects") or [],
            default_periods=request.data.get("defaultPeriods") or [],
            default_grading=request.data.get("defaultGrading") or "percentage",
        )
        return ok(data=_serialize_template(t), message="Template created.", status_code=201)


class AnnouncementListCreateView(APIView):
    permission_classes = [is_role("platformadmin")]

    def get(self, request):
        items = PlatformAnnouncement.objects.all()
        return ok(
            data=[
                {
                    "_id": str(a.id),
                    "id": str(a.id),
                    "title": a.title,
                    "content": a.content,
                    "isActive": a.is_active,
                    "createdAt": a.created_at.isoformat() if a.created_at else None,
                }
                for a in items
            ]
        )

    def post(self, request):
        a = PlatformAnnouncement.objects.create(
            title=request.data.get("title") or "",
            content=request.data.get("content") or "",
            created_by=request.user,
        )
        return ok(
            data={"_id": str(a.id), "title": a.title, "content": a.content, "isActive": a.is_active},
            message="Platform announcement published.",
            status_code=201,
        )


@api_view(["GET", "PATCH"])
@permission_classes([is_role("platformadmin")])
def platform_tickets(request, pk=None):
    if request.method == "GET":
        tickets = SupportTicket.objects.select_related("school", "created_by").all()
        return ok(data=[_serialize_ticket(t) for t in tickets])
    tk = SupportTicket.objects.select_related("school", "created_by").filter(id=pk).first()
    if not tk:
        return fail("Ticket not found.", 404)
    if request.data.get("status"):
        tk.status = request.data["status"]
    if request.data.get("adminReply") is not None:
        tk.admin_reply = request.data["adminReply"]
    tk.save()
    return ok(data=_serialize_ticket(tk), message="Ticket updated.")


# ── PUBLIC & SCHOOL-FACING ENDPOINTS ─────────────────────────────────────
@api_view(["GET"])
@permission_classes([AllowAny])
def public_templates(request):
    return ok(data=[_serialize_template(t) for t in SchoolTemplate.objects.filter(is_active=True)])


@api_view(["GET"])
@permission_classes([AllowAny])
def public_tenant_by_domain(request):
    host = (request.query_params.get("domain") or "").strip().lower()
    if not host:
        return fail("domain query parameter required.", 400)
    school = (
        School.objects.filter(custom_domain__iexact=host).first()
        or School.objects.filter(subdomain__iexact=host.split(".")[0]).first()
    )
    if not school:
        return fail("Tenant not found.", 404)
    return ok(
        data={
            "schoolName": school.school_name,
            "schoolCode": school.school_code,
            "logo": school.logo,
            "primaryColor": school.primary_color,
        }
    )


@api_view(["POST"])
@permission_classes([is_role("schooladmin")])
def apply_template_to_my_school(request):
    tpl = SchoolTemplate.objects.filter(id=request.data.get("templateId"), is_active=True).first()
    if not tpl:
        return fail("Template not found.", 404)
    provision_school_from_template(request.school, tpl)
    return ok(message=f"Applied template '{tpl.name}' to your school.")


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def school_platform_announcements(request):
    items = PlatformAnnouncement.objects.filter(is_active=True)[:10]
    return ok(
        data=[
            {
                "_id": str(a.id),
                "title": a.title,
                "content": a.content,
                "createdAt": a.created_at.isoformat() if a.created_at else None,
            }
            for a in items
        ]
    )


class SchoolSupportTicketView(APIView):
    permission_classes = [is_role("schooladmin")]

    def get(self, request):
        tickets = SupportTicket.objects.filter(school=request.school).select_related("school", "created_by")
        return ok(data=[_serialize_ticket(t) for t in tickets])

    def post(self, request):
        subject = (request.data.get("subject") or "").strip()
        message = (request.data.get("message") or "").strip()
        if not subject or not message:
            return fail("subject and message are required.", 400)
        tk = SupportTicket.objects.create(
            school=request.school,
            created_by=request.user,
            subject=subject,
            message=message,
            priority=request.data.get("priority") or "medium",
        )
        return ok(data=_serialize_ticket(tk), message="Support ticket submitted.", status_code=201)
