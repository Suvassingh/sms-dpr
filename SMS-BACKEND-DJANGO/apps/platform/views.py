import json
from datetime import date, timedelta
from decimal import Decimal
from django.db import transaction
from django.db.models import Count, ProtectedError, Q
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.views import APIView
from apps.accounts.models import (
    School,
    SchoolSettings,
    StudentProfile,
    TeacherProfile,
    User,
    default_enabled_modules,
)
from apps.accounts.views_saas import resolve_school_logo, serialize_settings
from apps.platform.models import (
    PlatformAnnouncement,
    SchoolTemplate,
    SubscriptionPlan,
    SupportTicket,
    TenantCustomization,
    TenantSubscription,
)
from apps.platform.services import ensure_default_school_templates, provision_school_from_template
from core.audit import log_audit
from core.limits import get_school_usage_summary
from core.mail import _send as send_mail_html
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
    try:
        sub = s.subscription
    except Exception:
        sub = None
    usage = get_school_usage_summary(s)
    admin_user = User.objects.filter(school=s, role="schooladmin").order_by("created_at").first()
    tpl_cust = TenantCustomization.objects.filter(school=s, key="onboarding_template").first()
    return {
        "_id": str(s.id),
        "id": str(s.id),
        "schoolName": s.school_name,
        "schoolCode": s.school_code,
        "schoolEmail": s.school_email,
        "schoolPhone": s.school_phone,
        "schoolAddress": s.school_address,
        "website": s.website,
        "logo": resolve_school_logo(s),
        "primaryColor": s.primary_color,
        "secondaryColor": s.secondary_color,
        "subdomain": s.subdomain,
        "customDomain": s.custom_domain,
        "status": s.status,
        "isVerified": s.is_verified,
        "adminName": admin_user.name if admin_user else "",
        "adminEmail": admin_user.email if admin_user else s.school_email,
        "adminPhone": admin_user.phone if admin_user else "",
        "onboardingTemplate": tpl_cust.config if (tpl_cust and isinstance(tpl_cust.config, dict)) else None,
        "usage": usage,
        "subscription": (
            {
                "_id": str(sub.id),
                "planId": str(sub.plan_id),
                "planName": sub.plan.name,
                "status": sub.status,
                "effectiveStatus": usage.get("subscriptionStatus", sub.status),
                "startsAt": sub.starts_at.isoformat(),
                "endsAt": sub.ends_at.isoformat() if sub.ends_at else None,
                "daysRemaining": usage.get("daysRemaining"),
                "isExpired": usage.get("isExpired", False),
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

        tpl = None
        tpl_id = request.data.get("templateId")
        if tpl_id:
            tpl = SchoolTemplate.objects.filter(id=tpl_id, is_active=True).first()
            if not tpl:
                return fail("Selected school template not found.", 400)

        with transaction.atomic():
            school = School.objects.create(
                school_name=school_name,
                school_code=generate_school_code(),
                school_email=request.data.get("schoolEmail") or admin_email,
                school_phone=request.data.get("schoolPhone") or "",
                school_address=request.data.get("schoolAddress") or "",
                subdomain=(request.data.get("subdomain") or "").strip().lower() or None,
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
            if tpl:
                provision_school_from_template(school, tpl)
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

        sub_val = request.data.get("subdomain")
        if "subdomain" in request.data and sub_val:
            sub_clean = str(sub_val).strip().lower()
            if School.objects.filter(subdomain__iexact=sub_clean).exclude(id=school.id).exists():
                return fail("Subdomain is already taken by another school.", 400)
        cd_val = request.data.get("customDomain")
        if "customDomain" in request.data and cd_val:
            cd_clean = str(cd_val).strip().lower()
            if School.objects.filter(custom_domain__iexact=cd_clean).exclude(id=school.id).exists():
                return fail("Custom domain is already taken by another school.", 400)

        for body_key, field in [
            ("schoolName", "school_name"),
            ("schoolEmail", "school_email"),
            ("schoolPhone", "school_phone"),
            ("schoolAddress", "school_address"),
            ("website", "website"),
            ("primaryColor", "primary_color"),
            ("secondaryColor", "secondary_color"),
            ("subdomain", "subdomain"),
            ("customDomain", "custom_domain"),
        ]:
            if body_key in request.data:
                raw = request.data[body_key]
                if "domain" in field:
                    setattr(school, field, (str(raw).strip().lower() or None) if raw else None)
                else:
                    setattr(school, field, str(raw).strip() if raw is not None else "")

        if "status" in request.data and request.data["status"]:
            new_status = request.data["status"]
            if new_status not in ("pending_review", "active", "suspended", "deactivated"):
                return fail("Invalid status.", 400)
            school.status = new_status

        school.save()

        if "adminName" in request.data or "adminPhone" in request.data:
            admin_user = User.objects.filter(school=school, role="schooladmin").order_by("created_at").first()
            if admin_user:
                if "adminName" in request.data and request.data["adminName"]:
                    admin_user.name = str(request.data["adminName"]).strip()
                if "adminPhone" in request.data and request.data["adminPhone"] is not None:
                    admin_user.phone = str(request.data["adminPhone"]).strip()
                admin_user.save()

        return ok(data=_serialize_tenant(school), message="Tenant updated.")

    def patch(self, request, pk):
        return self.put(request, pk)


class TenantConfigDetailView(APIView):
    permission_classes = [is_role("platformadmin")]

    def get(self, request, pk):
        school = School.objects.filter(id=pk).first()
        if not school:
            return fail("Tenant not found.", 404)
        st, _ = SchoolSettings.objects.get_or_create(school=school)
        data = serialize_settings(st)
        data["primaryColor"] = school.primary_color
        data["secondaryColor"] = school.secondary_color
        return ok(data=data)

    def put(self, request, pk):
        school = School.objects.filter(id=pk).first()
        if not school:
            return fail("Tenant not found.", 404)
        st, _ = SchoolSettings.objects.get_or_create(school=school)
        for body_key, field in [
            ("timezone", "timezone"),
            ("dateFormat", "date_format"),
            ("currencySymbol", "currency_symbol"),
            ("language", "language"),
            ("gradingScale", "grading_scale"),
            ("termStructure", "term_structure"),
        ]:
            if body_key in request.data and request.data[body_key] is not None:
                setattr(st, field, request.data[body_key])
        if "attendanceLockDays" in request.data and request.data["attendanceLockDays"] is not None:
            st.attendance_lock_days = int(request.data["attendanceLockDays"])
        st.save()
        for body_key, field in [("primaryColor", "primary_color"), ("secondaryColor", "secondary_color")]:
            if body_key in request.data and request.data[body_key]:
                setattr(school, field, request.data[body_key])
        school.save()
        data = serialize_settings(st)
        data["primaryColor"] = school.primary_color
        data["secondaryColor"] = school.secondary_color
        return ok(data=data, message="Tenant configuration saved.")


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


def _compute_subscription_dates(data: dict):
    today = timezone.localdate()
    starts_at_raw = data.get("startsAt")
    ends_at_raw = data.get("endsAt")
    duration_days = data.get("durationDays")

    starts_at = today
    if starts_at_raw:
        try:
            starts_at = date.fromisoformat(str(starts_at_raw)[:10])
        except ValueError:
            starts_at = today

    if ends_at_raw:
        try:
            ends_at = date.fromisoformat(str(ends_at_raw)[:10])
        except ValueError:
            ends_at = starts_at + timedelta(days=365)
    else:
        try:
            days = max(1, int(duration_days)) if duration_days is not None else 365
        except (TypeError, ValueError):
            days = 365
        ends_at = starts_at + timedelta(days=days)
    return starts_at, ends_at


def _apply_plan_to_school(school: School, plan: SubscriptionPlan, starts_at: date, ends_at: date, status: str = "active"):
    TenantSubscription.objects.update_or_create(
        school=school,
        defaults={
            "plan": plan,
            "status": status,
            "starts_at": starts_at,
            "ends_at": ends_at,
        },
    )
    if plan.included_modules:
        st, _ = SchoolSettings.objects.get_or_create(school=school)
        mods = dict(st.enabled_modules or default_enabled_modules())
        for k in list(mods.keys()):
            mods[k] = k in plan.included_modules
        st.enabled_modules = mods
        st.save(update_fields=["enabled_modules"])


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
    SchoolSettings.objects.get_or_create(school=school)

    plan_id = request.data.get("planId")
    if plan_id:
        plan = SubscriptionPlan.objects.filter(id=plan_id).first()
        if plan:
            starts_at, ends_at = _compute_subscription_dates(request.data)
            if ends_at >= starts_at:
                _apply_plan_to_school(school, plan, starts_at, ends_at, request.data.get("status") or "active")

    tpl_id = request.data.get("templateId")
    if tpl_id:
        tpl = SchoolTemplate.objects.filter(id=tpl_id, is_active=True).first()
        if tpl:
            provision_school_from_template(school, tpl)

    admin_user = User.objects.filter(school=school, role="schooladmin").order_by("created_at").first()
    recipient = (admin_user.email if admin_user else "") or school.school_email
    if recipient:
        try:
            send_mail_html(
                recipient,
                f"{school.school_name} Approved",
                f"<div style='font-family:sans-serif;padding:24px'><h2>School Approved</h2><p>Your school <b>{school.school_name}</b> ({school.school_code}) has been approved by Platform Admin. You can now sign in.</p></div>",
            )
        except Exception:
            pass
    return ok(data=_serialize_tenant(school), message="School approved and activated.")


@api_view(["POST"])
@permission_classes([is_role("platformadmin")])
def reject_registration(request, pk):
    school = School.objects.filter(id=pk).first()
    if not school:
        return fail("Tenant not found.", 404)
    reason = (request.data.get("reason") or "").strip()
    school.status = "deactivated"
    school.save(update_fields=["status"])
    admin_user = User.objects.filter(school=school, role="schooladmin").order_by("created_at").first()
    recipient = (admin_user.email if admin_user else "") or school.school_email
    if recipient:
        try:
            reason_html = f"<p><b>Reason:</b> {reason}</p>" if reason else ""
            send_mail_html(
                recipient,
                f"{school.school_name} Registration Update",
                f"<div style='font-family:sans-serif;padding:24px'><h2>Registration Not Approved</h2><p>Your registration request for <b>{school.school_name}</b> was rejected.</p>{reason_html}</div>",
            )
        except Exception:
            pass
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
        if "code" in request.data and (request.data["code"] or "").strip():
            new_code = request.data["code"].strip().upper()
            if SubscriptionPlan.objects.filter(code=new_code).exclude(id=p.id).exists():
                return fail("Plan code already exists.", 400)
            p.code = new_code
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
        if "maxStorageMb" in request.data:
            p.max_storage_mb = int(request.data["maxStorageMb"])
        p.save()

        if "includedModules" in request.data and isinstance(p.included_modules, list):
            for sub in TenantSubscription.objects.filter(plan=p).select_related("school"):
                st, _ = SchoolSettings.objects.get_or_create(school=sub.school)
                overrides_cust = TenantCustomization.objects.filter(school=sub.school, key="module_overrides").first()
                overrides = overrides_cust.config if (overrides_cust and isinstance(overrides_cust.config, dict)) else {}
                mods = dict(st.enabled_modules or default_enabled_modules())
                for k in list(mods.keys()):
                    if k in overrides:
                        mods[k] = bool(overrides[k])
                    elif p.included_modules and k not in p.included_modules:
                        mods[k] = False
                st.enabled_modules = mods
                st.save(update_fields=["enabled_modules"])

        return ok(data=_serialize_plan(p), message="Plan updated.")

    def delete(self, request, pk):
        p = SubscriptionPlan.objects.filter(id=pk).first()
        if not p:
            return fail("Plan not found.", 404)
        try:
            p.delete()
        except ProtectedError:
            return fail("Cannot delete plan while schools are subscribed to it. Reassign those schools first.", 400)
        return ok(message="Plan deleted.")


@api_view(["POST"])
@permission_classes([is_role("platformadmin")])
def assign_plan_to_tenant(request, pk):
    school = School.objects.filter(id=pk).first()
    plan = SubscriptionPlan.objects.filter(id=request.data.get("planId")).first()
    if not school or not plan:
        return fail("Tenant or plan not found.", 404)

    starts_at, ends_at = _compute_subscription_dates(request.data)
    if ends_at < starts_at:
        return fail("Subscription end date cannot be earlier than start date.", 400)

    status_val = request.data.get("status") or "active"
    if status_val not in ("trial", "active", "past_due", "cancelled"):
        return fail("Invalid subscription status.", 400)

    _apply_plan_to_school(school, plan, starts_at, ends_at, status_val)
    return ok(data=_serialize_tenant(school), message=f"Assigned {plan.name} to {school.school_name}.")


class TenantModuleAccessView(APIView):
    permission_classes = [is_role("platformadmin")]

    def _build_payload(self, school: School) -> dict:
        usage = get_school_usage_summary(school)
        st, _ = SchoolSettings.objects.get_or_create(school=school)
        return {
            "schoolId": str(school.id),
            "schoolName": school.school_name,
            "planName": usage.get("planName"),
            "includedModules": usage.get("includedModules", []),
            "enabledModules": st.enabled_modules or default_enabled_modules(),
            "moduleOverrides": usage.get("moduleOverrides", {}),
            "effectiveModules": usage.get("effectiveModules", {}),
        }

    def get(self, request, pk):
        school = School.objects.select_related("subscription__plan").filter(id=pk).first()
        if not school:
            return fail("Tenant not found.", 404)
        return ok(data=self._build_payload(school))

    def put(self, request, pk):
        school = School.objects.select_related("subscription__plan").filter(id=pk).first()
        if not school:
            return fail("Tenant not found.", 404)
        st, _ = SchoolSettings.objects.get_or_create(school=school)
        if isinstance(request.data.get("enabledModules"), dict):
            merged = dict(st.enabled_modules or default_enabled_modules())
            for k, v in request.data["enabledModules"].items():
                merged[str(k)] = bool(v)
            st.enabled_modules = merged
            st.save(update_fields=["enabled_modules"])
        if isinstance(request.data.get("moduleOverrides"), dict):
            clean_overrides = {str(k): bool(v) for k, v in request.data["moduleOverrides"].items()}
            if clean_overrides:
                TenantCustomization.objects.update_or_create(
                    school=school,
                    key="module_overrides",
                    defaults={"config": clean_overrides, "approved_by": request.user},
                )
                # Ensure SchoolSettings.enabled_modules unlocks any platform-forced-allowed modules
                if not isinstance(request.data.get("enabledModules"), dict):
                    merged = dict(st.enabled_modules or default_enabled_modules())
                    for k, v in clean_overrides.items():
                        if v is True:
                            merged[k] = True
                    st.enabled_modules = merged
                    st.save(update_fields=["enabled_modules"])
            else:
                TenantCustomization.objects.filter(school=school, key="module_overrides").delete()
        return ok(data=self._build_payload(school), tenant=_serialize_tenant(school), message="Tenant module access updated.")

    def post(self, request, pk):
        return self.put(request, pk)

    def delete(self, request, pk):
        school = School.objects.select_related("subscription__plan").filter(id=pk).first()
        if not school:
            return fail("Tenant not found.", 404)
        TenantCustomization.objects.filter(school=school, key="module_overrides").delete()
        st, _ = SchoolSettings.objects.get_or_create(school=school)
        sub = getattr(school, "subscription", None)
        mods = dict(default_enabled_modules())
        if sub and sub.plan and sub.plan.included_modules:
            for k in list(mods.keys()):
                mods[k] = k in sub.plan.included_modules
        st.enabled_modules = mods
        st.save(update_fields=["enabled_modules"])
        return ok(data=self._build_payload(school), message="Module access reset to plan defaults.")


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
            is_active=bool(request.data.get("isActive", True)),
        )
        return ok(data=_serialize_template(t), message="Template created.", status_code=201)


class TemplateDetailView(APIView):
    permission_classes = [is_role("platformadmin")]

    def put(self, request, pk):
        t = SchoolTemplate.objects.filter(id=pk).first()
        if not t:
            return fail("Template not found.", 404)
        for body_key, field in [
            ("name", "name"),
            ("description", "description"),
            ("defaultClasses", "default_classes"),
            ("defaultSubjects", "default_subjects"),
            ("defaultPeriods", "default_periods"),
            ("defaultGrading", "default_grading"),
        ]:
            if body_key in request.data:
                setattr(t, field, request.data[body_key])
        if "isActive" in request.data:
            t.is_active = bool(request.data["isActive"])
        t.save()
        return ok(data=_serialize_template(t), message="Template updated.")

    def delete(self, request, pk):
        deleted, _ = SchoolTemplate.objects.filter(id=pk).delete()
        if not deleted:
            return fail("Template not found.", 404)
        return ok(message="Template deleted.")


@api_view(["POST"])
@permission_classes([is_role("platformadmin")])
def seed_default_templates(request):
    created_count = ensure_default_school_templates()
    return ok(
        data=[_serialize_template(t) for t in SchoolTemplate.objects.all().order_by("name")],
        message=f"Seeded {created_count} new standard school template(s).",
    )


def _serialize_customization(c: TenantCustomization) -> dict:
    return {
        "_id": str(c.id),
        "id": str(c.id),
        "schoolId": str(c.school_id),
        "schoolName": c.school.school_name if c.school else "",
        "schoolCode": c.school.school_code if c.school else "",
        "key": c.key,
        "config": c.config or {},
        "approvedBy": c.approved_by.name if c.approved_by else "",
        "createdAt": c.created_at.isoformat() if c.created_at else None,
        "updatedAt": c.updated_at.isoformat() if c.updated_at else None,
    }


def _parse_config_payload(raw_cfg):
    if raw_cfg is None or raw_cfg == "":
        return {}
    if isinstance(raw_cfg, dict):
        return raw_cfg
    if isinstance(raw_cfg, str):
        parsed = json.loads(raw_cfg)
        if not isinstance(parsed, dict):
            raise ValueError("Configuration JSON must be an object.")
        return parsed
    raise ValueError("Configuration must be a JSON object.")


class CustomizationListCreateView(APIView):
    permission_classes = [is_role("platformadmin")]

    def get(self, request):
        qs = TenantCustomization.objects.select_related("school", "approved_by").exclude(
            key__in=["branding_logo_backup", "domain_config", "onboarding_template"]
        ).order_by("-updated_at")
        school_id = (request.query_params.get("schoolId") or "").strip()
        if school_id and school_id != "all":
            qs = qs.filter(school_id=school_id)
        search = (request.query_params.get("search") or "").strip()
        if search:
            qs = qs.filter(Q(key__icontains=search) | Q(school__school_name__icontains=search))
        return ok(data=[_serialize_customization(c) for c in qs])

    def post(self, request):
        school_id = request.data.get("schoolId")
        key = (request.data.get("key") or "").strip()
        if not school_id or not key:
            return fail("schoolId and key are required.", 400)
        school = School.objects.filter(id=school_id).first()
        if not school:
            return fail("Tenant not found.", 404)
        try:
            cfg = _parse_config_payload(request.data.get("config"))
        except Exception as exc:
            return fail(f"Invalid JSON config: {exc}", 400)

        if bool(request.data.get("upsert")):
            c, _ = TenantCustomization.objects.update_or_create(
                school=school,
                key=key,
                defaults={"config": cfg, "approved_by": request.user},
            )
            return ok(data=_serialize_customization(c), message="Customization saved.", status_code=201)

        if TenantCustomization.objects.filter(school=school, key=key).exists():
            return fail(f"Customization '{key}' already exists for {school.school_name}.", 400)
        c = TenantCustomization.objects.create(
            school=school,
            key=key,
            config=cfg,
            approved_by=request.user,
        )
        return ok(data=_serialize_customization(c), message="Customization created.", status_code=201)


class CustomizationDetailView(APIView):
    permission_classes = [is_role("platformadmin")]

    def get(self, request, pk):
        c = TenantCustomization.objects.select_related("school", "approved_by").filter(id=pk).first()
        if not c:
            return fail("Customization not found.", 404)
        return ok(data=_serialize_customization(c))

    def put(self, request, pk):
        c = TenantCustomization.objects.select_related("school", "approved_by").filter(id=pk).first()
        if not c:
            return fail("Customization not found.", 404)
        if "schoolId" in request.data and request.data["schoolId"]:
            school = School.objects.filter(id=request.data["schoolId"]).first()
            if not school:
                return fail("Tenant not found.", 404)
            c.school = school
        if "key" in request.data and (request.data["key"] or "").strip():
            new_key = request.data["key"].strip()
            if TenantCustomization.objects.filter(school=c.school, key=new_key).exclude(id=c.id).exists():
                return fail(f"Customization '{new_key}' already exists for this school.", 400)
            c.key = new_key
        if "config" in request.data:
            try:
                c.config = _parse_config_payload(request.data.get("config"))
            except Exception as exc:
                return fail(f"Invalid JSON config: {exc}", 400)
        c.approved_by = request.user
        c.save()
        return ok(data=_serialize_customization(c), message="Customization updated.")

    def delete(self, request, pk):
        deleted, _ = TenantCustomization.objects.filter(id=pk).delete()
        if not deleted:
            return fail("Customization not found.", 404)
        return ok(message="Customization deleted.")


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
                    "message": a.content,
                    "isActive": a.is_active,
                    "createdAt": a.created_at.isoformat() if a.created_at else None,
                }
                for a in items
            ]
        )

    def post(self, request):
        title = (request.data.get("title") or "").strip()
        text = (request.data.get("content") or request.data.get("message") or "").strip()
        if not title or not text:
            return fail("title and message are required.", 400)
        a = PlatformAnnouncement.objects.create(
            title=title,
            content=text,
            created_by=request.user,
        )

        # Deliver platform announcement in-app to active users in active schools + email school admins
        from apps.communication.models import Notification

        recipients = list(
            User.objects.filter(school__status="active", is_active=True)
            .exclude(role="platformadmin")
            .select_related("school")[:2000]
        )
        notifs = [
            Notification(
                school=u.school,
                user=u,
                title=f"[Platform Announcement] {a.title}",
                message=a.content,
                category="platform",
                channel="in_app",
                link="/notices",
            )
            for u in recipients
            if u.school_id
        ]
        if notifs:
            Notification.objects.bulk_create(notifs)

        school_ids = {str(u.school_id) for u in recipients if u.school_id}
        if request.data.get("sendEmail", True):
            admin_emails = {
                u.email
                for u in recipients
                if u.role == "schooladmin" and u.email
            }
            for em in admin_emails:
                try:
                    send_mail_html(
                        em,
                        f"[Platform Announcement] {a.title}",
                        f'<div style="font-family:sans-serif;padding:20px"><h3>{a.title}</h3><p>{a.content}</p></div>',
                    )
                except Exception:
                    pass

        return ok(
            data={
                "_id": str(a.id),
                "id": str(a.id),
                "title": a.title,
                "content": a.content,
                "message": a.content,
                "isActive": a.is_active,
                "schoolsNotified": len(school_ids),
                "usersNotified": len(notifs),
            },
            message=f"Platform announcement published to {len(school_ids)} school(s).",
            status_code=201,
        )


class AnnouncementDetailView(APIView):
    permission_classes = [is_role("platformadmin")]

    def patch(self, request, pk):
        a = PlatformAnnouncement.objects.filter(id=pk).first()
        if not a:
            return fail("Announcement not found.", 404)
        if "title" in request.data and (request.data["title"] or "").strip():
            a.title = request.data["title"].strip()
        if "content" in request.data or "message" in request.data:
            a.content = (request.data.get("content") or request.data.get("message") or "").strip()
        if "isActive" in request.data:
            a.is_active = bool(request.data["isActive"])
        a.save()
        return ok(
            data={"_id": str(a.id), "title": a.title, "content": a.content, "message": a.content, "isActive": a.is_active},
            message="Announcement updated.",
        )

    def delete(self, request, pk):
        deleted, _ = PlatformAnnouncement.objects.filter(id=pk).delete()
        if not deleted:
            return fail("Announcement not found.", 404)
        return ok(message="Announcement deleted.")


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
    if not SchoolTemplate.objects.exists():
        ensure_default_school_templates()
    return ok(data=[_serialize_template(t) for t in SchoolTemplate.objects.filter(is_active=True).order_by("name")])


@api_view(["GET"])
@permission_classes([AllowAny])
def public_tenant_by_domain(request):
    raw_host = (request.query_params.get("domain") or "").strip().lower()
    if not raw_host:
        return fail("domain query parameter required.", 400)
    host = raw_host.split("://", 1)[-1].split("/", 1)[0].split(":", 1)[0].strip(".")
    if not host:
        return fail("domain query parameter required.", 400)

    school = School.objects.filter(custom_domain__iexact=host).first()
    if not school:
        school = School.objects.filter(subdomain__iexact=host).first()
    if not school and "." in host:
        slug = host.split(".", 1)[0]
        if slug and slug not in ("www", "localhost", "127"):
            school = School.objects.filter(subdomain__iexact=slug).first()
    if not school:
        return fail("Tenant not found.", 404)
    return ok(
        data={
            "schoolId": str(school.id),
            "schoolName": school.school_name,
            "schoolCode": school.school_code,
            "subdomain": school.subdomain,
            "customDomain": school.custom_domain,
            "logo": resolve_school_logo(school),
            "primaryColor": school.primary_color,
            "secondaryColor": school.secondary_color,
            "website": school.website,
        }
    )


@api_view(["POST"])
@permission_classes([is_role("schooladmin")])
def apply_template_to_my_school(request):
    tpl = SchoolTemplate.objects.filter(id=request.data.get("templateId"), is_active=True).first()
    if not tpl:
        return fail("Template not found.", 404)
    summary = provision_school_from_template(request.school, tpl)
    log_audit(request, "school.template_applied", "SchoolTemplate", str(tpl.id), summary)
    return ok(data=summary, message=f"Applied template '{tpl.name}' to your school.")


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def school_customizations(request):
    items = (
        TenantCustomization.objects.filter(school=request.school)
        .exclude(key__in=["branding_logo_backup", "domain_config", "onboarding_template"])
        .order_by("key")
    )
    return ok(data=[_serialize_customization(c) for c in items])


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def school_platform_announcements(request):
    items = PlatformAnnouncement.objects.filter(is_active=True)[:10]
    return ok(
        data=[
            {
                "_id": str(a.id),
                "id": str(a.id),
                "title": a.title,
                "content": a.content,
                "message": a.content,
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
