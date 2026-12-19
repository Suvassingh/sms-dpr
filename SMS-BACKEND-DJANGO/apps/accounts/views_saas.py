import base64
import io
import os
import socket
from datetime import date
from django.conf import settings
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView
from apps.accounts.models import (
    AcademicSession,
    AuditLog,
    SchoolSettings,
    default_enabled_modules,
    default_notification_prefs,
)
from core.audit import log_audit
from core.limits import check_storage_limit, get_school_usage_summary
from core.permissions import is_role
from core.responses import fail, ok


def _parse_date(val) -> date:
    if isinstance(val, date):
        return val
    return date.fromisoformat(str(val)[:10])


def serialize_session(s: AcademicSession) -> dict:
    return {
        "_id": str(s.id),
        "id": str(s.id),
        "school": str(s.school_id),
        "name": s.name,
        "startDate": s.start_date.isoformat(),
        "endDate": s.end_date.isoformat(),
        "isCurrent": s.is_current,
        "createdAt": s.created_at.isoformat() if s.created_at else None,
    }


def serialize_settings(st: SchoolSettings) -> dict:
    return {
        "_id": str(st.id),
        "id": str(st.id),
        "school": str(st.school_id),
        "timezone": st.timezone,
        "dateFormat": st.date_format,
        "currencySymbol": st.currency_symbol,
        "language": st.language,
        "gradingScale": st.grading_scale,
        "termStructure": st.term_structure,
        "attendanceLockDays": st.attendance_lock_days,
        "enabledModules": st.enabled_modules or default_enabled_modules(),
        "notificationPrefs": st.notification_prefs or default_notification_prefs(),
        "updatedAt": st.updated_at.isoformat() if st.updated_at else None,
    }


def serialize_audit(a: AuditLog) -> dict:
    return {
        "_id": str(a.id),
        "id": str(a.id),
        "actorId": str(a.actor_id) if a.actor_id else None,
        "actorName": a.actor_name,
        "actorRole": a.actor_role,
        "action": a.action,
        "entityType": a.entity_type,
        "resource": a.entity_type,
        "entityId": a.entity_id,
        "resourceId": a.entity_id,
        "changes": a.changes or {},
        "metadata": a.changes or {},
        "ipAddress": a.ip_address,
        "createdAt": a.created_at.isoformat() if a.created_at else None,
    }


def resolve_school_logo(school) -> str:
    if not school:
        return ""
    if getattr(school, "logo_file", None) and school.logo_file.name:
        try:
            if os.path.exists(school.logo_file.path):
                return school.logo or school.logo_file.url
        except Exception:
            pass
    try:
        from apps.platform.models import TenantCustomization

        backup = TenantCustomization.objects.filter(school=school, key="branding_logo_backup").first()
        if backup and isinstance(backup.config, dict) and backup.config.get("dataUri"):
            return backup.config["dataUri"]
    except Exception:
        pass
    return school.logo or ""


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def get_school_config(request):
    school = request.school
    st, _ = SchoolSettings.objects.get_or_create(school=school)
    sessions = list(AcademicSession.objects.filter(school=school).order_by("-start_date"))
    current = next((s for s in sessions if s.is_current), None)
    sub = getattr(school, "subscription", None)
    included_modules = (sub.plan.included_modules or []) if (sub and sub.plan) else []
    usage = get_school_usage_summary(school)

    from apps.platform.models import TenantCustomization
    from apps.platform.models_enterprise import Branch

    cust_qs = (
        TenantCustomization.objects.filter(school=school)
        .exclude(key__in=["branding_logo_backup", "domain_config", "onboarding_template"])
        .order_by("key")
    )
    customizations = [
        {
            "_id": str(c.id),
            "id": str(c.id),
            "key": c.key,
            "config": c.config or {},
            "updatedAt": c.updated_at.isoformat() if c.updated_at else None,
        }
        for c in cust_qs
    ]
    customizations_map = {c["key"]: c["config"] for c in customizations}
    tpl_cust = TenantCustomization.objects.filter(school=school, key="onboarding_template").first()
    onboarding_tpl = tpl_cust.config if (tpl_cust and isinstance(tpl_cust.config, dict)) else None
    branches_qs = Branch.objects.filter(school=school, is_active=True).order_by("-is_main", "name")
    branches = [
        {
            "_id": str(b.id),
            "id": str(b.id),
            "name": b.name,
            "code": b.code,
            "isMain": b.is_main,
            "isActive": b.is_active,
        }
        for b in branches_qs
    ]
    user_branch = getattr(request.user, "branch", None) if getattr(request.user, "branch_id", None) else None
    assigned_branch = (
        {
            "_id": str(user_branch.id),
            "id": str(user_branch.id),
            "name": user_branch.name,
            "code": user_branch.code,
        }
        if user_branch
        else None
    )

    return ok(
        data={
            "schoolId": str(school.id),
            "schoolName": school.school_name,
            "schoolCode": school.school_code,
            "schoolEmail": school.school_email,
            "schoolPhone": school.school_phone,
            "schoolAddress": school.school_address,
            "website": school.website,
            "subdomain": school.subdomain,
            "customDomain": school.custom_domain,
            "logo": resolve_school_logo(school),
            "primaryColor": school.primary_color,
            "secondaryColor": school.secondary_color,
            "status": school.status,
            "includedModules": included_modules,
            "effectiveModules": usage.get("effectiveModules", {}),
            "usage": usage,
            "settings": serialize_settings(st),
            "currentSession": serialize_session(current) if current else None,
            "sessions": [serialize_session(s) for s in sessions],
            "customizations": customizations,
            "customizationsMap": customizations_map,
            "onboardingTemplate": onboarding_tpl,
            "domainConfig": _build_domain_payload(school, request),
            "branches": branches,
            "assignedBranch": assigned_branch,
        }
    )


class SchoolSettingsView(APIView):
    permission_classes = [is_role("schooladmin")]

    def get(self, request):
        st, _ = SchoolSettings.objects.get_or_create(school=request.school)
        return ok(data=serialize_settings(st))

    def put(self, request):
        st, _ = SchoolSettings.objects.get_or_create(school=request.school)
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
        if isinstance(request.data.get("enabledModules"), dict):
            merged = dict(st.enabled_modules or default_enabled_modules())
            merged.update(request.data["enabledModules"])
            sub = getattr(request.school, "subscription", None)
            if sub and sub.plan and sub.plan.included_modules:
                for k in list(merged.keys()):
                    if k not in sub.plan.included_modules:
                        merged[k] = False
            st.enabled_modules = merged
        if isinstance(request.data.get("notificationPrefs"), dict):
            merged = dict(st.notification_prefs or default_notification_prefs())
            merged.update(request.data["notificationPrefs"])
            st.notification_prefs = merged
        st.save()

        school = request.school
        for body_key, field in [("primaryColor", "primary_color"), ("secondaryColor", "secondary_color")]:
            if body_key in request.data and request.data[body_key]:
                setattr(school, field, request.data[body_key])
        school.save()

        log_audit(request, "settings.updated", "SchoolSettings", str(st.id), {"keys": list(request.data.keys())})
        return ok(data=serialize_settings(st), message="Settings saved.")


class SchoolLogoUploadView(APIView):
    permission_classes = [is_role("schooladmin")]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        logo_file = request.FILES.get("logo")
        if not logo_file:
            return fail("Logo file is required.", 400)
        allowed_storage, storage_msg = check_storage_limit(request.school, int(logo_file.size or 0))
        if not allowed_storage:
            return fail(storage_msg, 403)
        school = request.school
        school.logo_file = logo_file
        school.save(update_fields=["logo_file"])
        school.logo = request.build_absolute_uri(school.logo_file.url)
        school.save(update_fields=["logo"])

        try:
            from PIL import Image
            from apps.platform.models import TenantCustomization

            school.logo_file.open("rb")
            img = Image.open(school.logo_file)
            img.thumbnail((200, 200))
            buf = io.BytesIO()
            if img.mode not in ("RGB", "RGBA"):
                img = img.convert("RGBA")
            img.save(buf, format="PNG")
            b64 = base64.b64encode(buf.getvalue()).decode("ascii")
            TenantCustomization.objects.update_or_create(
                school=school,
                key="branding_logo_backup",
                defaults={"config": {"dataUri": f"data:image/png;base64,{b64}"}},
            )
            school.logo_file.close()
        except Exception:
            pass

        log_audit(request, "school.logo_updated", "School", str(school.id))
        return ok(data={"logo": school.logo}, message="School logo updated.")

    def delete(self, request):
        school = request.school
        if getattr(school, "logo_file", None):
            try:
                school.logo_file.delete(save=False)
            except Exception:
                pass
        school.logo_file = None
        school.logo = ""
        school.save(update_fields=["logo_file", "logo"])
        try:
            from apps.platform.models import TenantCustomization

            TenantCustomization.objects.filter(school=school, key="branding_logo_backup").delete()
        except Exception:
            pass
        log_audit(request, "school.logo_removed", "School", str(school.id))
        return ok(data={"logo": ""}, message="School logo removed.")


class AcademicSessionListCreateView(APIView):
    permission_classes = [is_role("schooladmin")]

    def get(self, request):
        sessions = AcademicSession.objects.filter(school=request.school).order_by("-start_date")
        return ok(data=[serialize_session(s) for s in sessions])

    def post(self, request):
        name = (request.data.get("name") or "").strip()
        start_date = request.data.get("startDate")
        end_date = request.data.get("endDate")
        is_current = bool(request.data.get("isCurrent", False))
        if not name or not start_date or not end_date:
            return fail("name, startDate and endDate are required.", 400)
        if AcademicSession.objects.filter(school=request.school, name=name).exists():
            return fail("Academic session already exists.", 400)

        with transaction.atomic():
            if is_current:
                AcademicSession.objects.filter(school=request.school, is_current=True).update(is_current=False)
            session = AcademicSession.objects.create(
                school=request.school,
                name=name,
                start_date=_parse_date(start_date),
                end_date=_parse_date(end_date),
                is_current=is_current,
            )
            log_audit(request, "session.created", "AcademicSession", str(session.id), {"name": name})
        return ok(data=serialize_session(session), message="Academic session created.", status_code=201)


class AcademicSessionDetailView(APIView):
    permission_classes = [is_role("schooladmin")]

    def put(self, request, pk):
        session = AcademicSession.objects.filter(id=pk, school=request.school).first()
        if not session:
            return fail("Academic session not found.", 404)
        if "name" in request.data and request.data["name"]:
            session.name = request.data["name"].strip()
        if "startDate" in request.data and request.data["startDate"]:
            session.start_date = _parse_date(request.data["startDate"])
        if "endDate" in request.data and request.data["endDate"]:
            session.end_date = _parse_date(request.data["endDate"])
        session.save()
        log_audit(request, "session.updated", "AcademicSession", str(session.id))
        return ok(data=serialize_session(session), message="Academic session updated.")

    def delete(self, request, pk):
        session = AcademicSession.objects.filter(id=pk, school=request.school).first()
        if not session:
            return fail("Academic session not found.", 404)
        session.delete()
        log_audit(request, "session.deleted", "AcademicSession", str(pk))
        return ok(message="Academic session deleted.")


@api_view(["PATCH"])
@permission_classes([is_role("schooladmin")])
def activate_session(request, pk):
    session = AcademicSession.objects.filter(id=pk, school=request.school).first()
    if not session:
        return fail("Academic session not found.", 404)
    with transaction.atomic():
        AcademicSession.objects.filter(school=request.school, is_current=True).update(is_current=False)
        session.is_current = True
        session.save(update_fields=["is_current"])
        log_audit(request, "session.activated", "AcademicSession", str(session.id), {"name": session.name})
    return ok(data=serialize_session(session), message=f"Session {session.name} is now active.")


@api_view(["GET"])
@permission_classes([is_role("schooladmin")])
def get_audit_logs(request):
    qs = AuditLog.objects.filter(school=request.school)
    resource = (request.query_params.get("entityType") or request.query_params.get("resource") or "").strip()
    if resource and resource != "all":
        qs = qs.filter(entity_type__iexact=resource)
    action = (request.query_params.get("action") or "").strip()
    if action:
        qs = qs.filter(action__icontains=action)
    actor = (request.query_params.get("actor") or request.query_params.get("user") or "").strip()
    if actor:
        qs = qs.filter(Q(actor_name__icontains=actor) | Q(actor_role__icontains=actor))
    start_date = (request.query_params.get("startDate") or "").strip()
    if start_date:
        try:
            qs = qs.filter(created_at__date__gte=_parse_date(start_date))
        except Exception:
            pass
    end_date = (request.query_params.get("endDate") or "").strip()
    if end_date:
        try:
            qs = qs.filter(created_at__date__lte=_parse_date(end_date))
        except Exception:
            pass

    total = qs.count()
    limit = min(200, max(1, int(request.query_params.get("limit") or 25)))
    page = max(1, int(request.query_params.get("page") or 1))
    total_pages = max(1, (total + limit - 1) // limit)
    offset = (page - 1) * limit
    logs = list(qs[offset : offset + limit])
    return ok(
        data=[serialize_audit(a) for a in logs],
        count=len(logs),
        total=total,
        page=page,
        limit=limit,
        totalPages=total_pages,
    )


def _build_domain_payload(school, request=None) -> dict:
    from apps.platform.models import TenantCustomization

    base_domain = (getattr(settings, "PLATFORM_BASE_DOMAIN", "") or "sajilopathshala.com").strip().lower()
    cname_target = f"domains.{base_domain}"
    token = f"sms-verify-{school.id.hex[:16]}"
    cust = TenantCustomization.objects.filter(school=school, key="domain_config").first()
    cfg = dict(cust.config) if (cust and isinstance(cust.config, dict)) else {}
    cfg.setdefault("verificationToken", token)
    cfg.setdefault("customDomainVerified", False)

    subdomain = school.subdomain or ""
    custom_domain = school.custom_domain or ""
    preview_path = f"/login?school={subdomain}" if subdomain else "/login"
    return {
        "subdomain": subdomain,
        "subdomainUrl": f"https://{subdomain}.{base_domain}" if subdomain else "",
        "platformBaseDomain": base_domain,
        "previewPath": preview_path,
        "customDomain": custom_domain,
        "customDomainVerified": bool(cfg.get("customDomainVerified", False)) if custom_domain else False,
        "verificationToken": cfg.get("verificationToken", token),
        "cnameTarget": cname_target,
        "verifiedAt": cfg.get("verifiedAt"),
        "lastCheckedAt": cfg.get("lastCheckedAt"),
        "dnsRecords": [
            {"type": "CNAME", "host": custom_domain or "portal.yourschool.edu", "value": cname_target},
            {"type": "TXT", "host": f"_sms-verify.{custom_domain}" if custom_domain else "_sms-verify", "value": cfg.get("verificationToken", token)},
        ],
    }


class SchoolDomainConfigView(APIView):
    permission_classes = [is_role("schooladmin")]

    def get(self, request):
        return ok(data=_build_domain_payload(request.school, request))

    def put(self, request):
        from apps.platform.models import TenantCustomization
        from apps.platform.services import validate_and_normalize_domains

        school = request.school
        has_sub = "subdomain" in request.data
        has_cd = "customDomain" in request.data
        clean_sub, clean_cd, err = validate_and_normalize_domains(
            school=school,
            subdomain_raw=request.data.get("subdomain") if has_sub else school.subdomain,
            custom_domain_raw=request.data.get("customDomain") if has_cd else school.custom_domain,
            check_sub=has_sub,
            check_cd=has_cd,
        )
        if err:
            return fail(err, 400)

        old_cd = (school.custom_domain or "").lower()
        if has_sub:
            school.subdomain = clean_sub
        if has_cd:
            school.custom_domain = clean_cd
        school.save(update_fields=["subdomain", "custom_domain"])

        new_cd = (school.custom_domain or "").lower()
        cust, _ = TenantCustomization.objects.get_or_create(
            school=school,
            key="domain_config",
            defaults={"config": {"verificationToken": f"sms-verify-{school.id.hex[:16]}", "customDomainVerified": False}},
        )
        cfg = dict(cust.config or {})
        cfg.setdefault("verificationToken", f"sms-verify-{school.id.hex[:16]}")
        if old_cd != new_cd:
            cfg["customDomainVerified"] = False
            cfg["verifiedAt"] = None
        cust.config = cfg
        cust.approved_by = request.user
        cust.save()

        log_audit(
            request,
            "school.domain_updated",
            "School",
            str(school.id),
            {"subdomain": school.subdomain or "", "customDomain": school.custom_domain or ""},
        )
        return ok(data=_build_domain_payload(school, request), message="Domain configuration saved.")


@api_view(["POST"])
@permission_classes([is_role("schooladmin")])
def verify_school_domain(request):
    from apps.platform.models import TenantCustomization

    school = request.school
    if not school.custom_domain and not school.subdomain:
        return fail("Configure a subdomain or custom domain first.", 400)

    cust, _ = TenantCustomization.objects.get_or_create(
        school=school,
        key="domain_config",
        defaults={"config": {"verificationToken": f"sms-verify-{school.id.hex[:16]}", "customDomainVerified": False}},
    )
    cfg = dict(cust.config or {})
    now_iso = timezone.now().isoformat()
    cfg["lastCheckedAt"] = now_iso

    if not school.custom_domain:
        cfg["customDomainVerified"] = False
        cust.config = cfg
        cust.save()
        log_audit(request, "school.domain_verified", "School", str(school.id), {"subdomain": school.subdomain})
        payload = _build_domain_payload(school, request)
        payload["dnsResolved"] = True
        payload["resolvedIps"] = []
        payload["verified"] = True
        payload["domain"] = school.subdomain
        return ok(data=payload, message=f"Subdomain '{school.subdomain}' is active.")

    resolved_ips: list[str] = []
    dns_resolved = False
    try:
        _, _, resolved_ips = socket.gethostbyname_ex(school.custom_domain)
        dns_resolved = len(resolved_ips) > 0
    except Exception:
        dns_resolved = False

    confirm_dns = bool(request.data.get("confirmDns"))
    verified = dns_resolved or confirm_dns
    cfg["customDomainVerified"] = verified
    if verified:
        cfg["verifiedAt"] = now_iso
    cust.config = cfg
    cust.approved_by = request.user
    cust.save()

    log_audit(
        request,
        "school.domain_verified" if verified else "school.domain_check_pending",
        "School",
        str(school.id),
        {"customDomain": school.custom_domain, "verified": verified, "dnsResolved": dns_resolved},
    )
    payload = _build_domain_payload(school, request)
    payload["dnsResolved"] = dns_resolved
    payload["resolvedIps"] = resolved_ips
    payload["verified"] = verified
    payload["domain"] = school.custom_domain
    msg = (
        f"Custom domain '{school.custom_domain}' verified successfully."
        if verified
        else f"DNS records for '{school.custom_domain}' have not propagated yet. Point your CNAME/TXT records and retry (or confirm DNS verification)."
    )
    return ok(data=payload, message=msg)
