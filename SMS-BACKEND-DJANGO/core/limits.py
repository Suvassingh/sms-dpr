import os
from django.utils import timezone
from apps.accounts.models import SchoolSettings, StudentDocument, StudentProfile, User, default_enabled_modules


def _safe_file_size(file_field) -> int:
    if not file_field:
        return 0
    try:
        if file_field.name and os.path.exists(file_field.path):
            return int(file_field.size or 0)
    except Exception:
        pass
    return 0


def get_school_storage_bytes(school) -> int:
    if not school:
        return 0
    total = _safe_file_size(getattr(school, "logo_file", None))
    try:
        from apps.materials.models import StudyMaterial

        for m in StudyMaterial.objects.filter(school=school).only("file"):
            total += _safe_file_size(m.file)
    except Exception:
        pass
    try:
        for d in StudentDocument.objects.filter(school=school).only("file"):
            total += _safe_file_size(d.file)
    except Exception:
        pass
    try:
        from apps.hr.models import StaffDocument

        for sd in StaffDocument.objects.filter(school=school).only("file"):
            total += _safe_file_size(sd.file)
    except Exception:
        pass
    try:
        from apps.homework.models import HomeworkSubmission

        for hs in HomeworkSubmission.objects.filter(homework__school=school).only("file"):
            total += _safe_file_size(hs.file)
    except Exception:
        pass
    return total


def _get_tenant_module_overrides(school) -> dict:
    if not school:
        return {}
    try:
        from apps.platform.models import TenantCustomization

        cust = TenantCustomization.objects.filter(school=school, key="module_overrides").first()
        if cust and isinstance(cust.config, dict):
            return {str(k): bool(v) for k, v in cust.config.items()}
    except Exception:
        pass
    return {}


def check_subscription_active(school):
    """Validate school status and TenantSubscription status/expiry."""
    if not school:
        return True, None
    if school.status == "pending_review":
        return False, "Your school registration is pending approval by Platform Admin."
    if school.status in ("suspended", "deactivated"):
        return False, "School subscription suspended or deactivated."
    try:
        sub = school.subscription
    except Exception:
        sub = None
    if not sub:
        return True, None
    if sub.status not in ("active", "trial"):
        return False, f"School subscription is {sub.status}. Please renew or contact platform support."
    if sub.ends_at and sub.ends_at < timezone.localdate():
        return False, "School subscription has expired. Please renew your plan."
    return True, None


def check_student_limit(school, adding: int = 1):
    """Return (allowed: bool, message: str | None) based on the school's subscription plan."""
    ok_sub, msg = check_subscription_active(school)
    if not ok_sub:
        return False, msg
    sub = getattr(school, "subscription", None)
    if not sub or not sub.plan:
        return True, None
    max_students = sub.plan.max_students
    if max_students is not None and max_students > 0:
        current = StudentProfile.objects.filter(school=school).count()
        if current + adding > max_students:
            return False, f"Student limit reached ({current}/{max_students}). Upgrade your plan."
    return True, None


def check_staff_limit(school, adding: int = 1):
    """Return (allowed: bool, message: str | None) based on the school's subscription plan."""
    ok_sub, msg = check_subscription_active(school)
    if not ok_sub:
        return False, msg
    sub = getattr(school, "subscription", None)
    if not sub or not sub.plan:
        return True, None
    max_staff = sub.plan.max_staff
    if max_staff is not None and max_staff > 0:
        current = User.objects.filter(
            school=school, role__in=["teacher", "accountant", "receptionist", "librarian"]
        ).count()
        if current + adding > max_staff:
            return False, f"Staff limit reached ({current}/{max_staff}). Upgrade your plan."
    return True, None


def check_storage_limit(school, added_bytes: int = 0):
    """Return (allowed: bool, message: str | None) based on max_storage_mb."""
    ok_sub, msg = check_subscription_active(school)
    if not ok_sub:
        return False, msg
    sub = getattr(school, "subscription", None)
    if not sub or not sub.plan:
        return True, None
    max_mb = sub.plan.max_storage_mb
    if max_mb is not None and max_mb > 0:
        max_bytes = max_mb * 1024 * 1024
        used_bytes = get_school_storage_bytes(school)
        if used_bytes + added_bytes > max_bytes:
            used_mb = round(used_bytes / (1024 * 1024), 2)
            return False, f"Storage limit exceeded ({used_mb} MB / {max_mb} MB). Upgrade your plan."
    return True, None


def check_module_access(school, module_key: str):
    """Check SubscriptionPlan.included_modules, platform overrides, and SchoolSettings.enabled_modules."""
    if not school:
        return True, None
    ok_sub, msg = check_subscription_active(school)
    if not ok_sub:
        return False, msg

    overrides = _get_tenant_module_overrides(school)
    if module_key in overrides and overrides[module_key] is False:
        return False, f"Module '{module_key}' is disabled by platform administrator."

    bypass_plan = overrides.get(module_key) is True
    sub = getattr(school, "subscription", None)
    if sub and sub.plan and not bypass_plan:
        included = sub.plan.included_modules or []
        if included and module_key not in included:
            return False, f"Module '{module_key}' is not included in your current subscription plan."

    st = SchoolSettings.objects.filter(school=school).first()
    if st and isinstance(st.enabled_modules, dict):
        if st.enabled_modules.get(module_key, True) is False:
            return False, f"Module '{module_key}' is currently disabled for this school."
    return True, None


MODULE_PATH_MAP = (
    ("/api/library", "library"),
    ("/api/study-materials", "materials"),
    ("/api/transport", "transport"),
    ("/api/hostel", "hostel"),
    ("/api/inventory", "inventory"),
    ("/api/hr", "hr"),
    ("/api/frontoffice", "frontoffice"),
    ("/api/ai", "ai"),
    ("/api/homework", "homework"),
    ("/api/timetable", "timetable"),
    ("/api/periods", "timetable"),
    ("/api/notices", "notices"),
    ("/api/chat", "chat"),
    ("/api/badges", "gamification"),
    ("/api/challenges", "gamification"),
    ("/api/leaderboard", "gamification"),
    ("/api/my-rank", "gamification"),
    ("/api/star-student", "gamification"),
    ("/api/attendance", "attendance"),
    ("/api/fees", "fees"),
    ("/api/finance", "fees"),
    ("/api/exams", "exams"),
    ("/api/tests", "exams"),
    ("/api/school-exams", "exams"),
)


def check_path_module_access(school, path: str):
    if not school or not path:
        return True, None
    for prefix, mod_key in MODULE_PATH_MAP:
        if path == prefix or path.startswith(prefix + "/") or path.startswith(prefix + "?"):
            return check_module_access(school, mod_key)
    return True, None


def get_school_usage_summary(school) -> dict:
    if not school:
        return {}
    students = StudentProfile.objects.filter(school=school).count()
    staff = User.objects.filter(
        school=school, role__in=["teacher", "accountant", "receptionist", "librarian"]
    ).count()
    used_bytes = get_school_storage_bytes(school)
    used_mb = round(used_bytes / (1024 * 1024), 2)

    try:
        sub = school.subscription
    except Exception:
        sub = None

    plan = sub.plan if sub else None
    st = SchoolSettings.objects.filter(school=school).first()
    enabled_map = dict(default_enabled_modules())
    if st and isinstance(st.enabled_modules, dict):
        enabled_map.update(st.enabled_modules)
    if plan and plan.included_modules:
        for k in list(enabled_map.keys()):
            if k not in plan.included_modules:
                enabled_map[k] = False

    overrides = _get_tenant_module_overrides(school)
    for k, v in overrides.items():
        if v is True:
            enabled_map[k] = st.enabled_modules.get(k, True) if (st and isinstance(st.enabled_modules, dict)) else True
        else:
            enabled_map[k] = False

    today = timezone.localdate()
    starts_at = sub.starts_at.isoformat() if (sub and sub.starts_at) else None
    ends_at = sub.ends_at.isoformat() if (sub and sub.ends_at) else None
    is_expired = bool(sub and sub.ends_at and sub.ends_at < today)
    days_remaining = (sub.ends_at - today).days if (sub and sub.ends_at) else None
    raw_status = sub.status if sub else "active"
    effective_status = "expired" if is_expired else raw_status

    return {
        "students": students,
        "maxStudents": plan.max_students if plan else None,
        "staff": staff,
        "maxStaff": plan.max_staff if plan else None,
        "storageUsedMb": used_mb,
        "maxStorageMb": plan.max_storage_mb if plan else None,
        "planName": plan.name if plan else "Unassigned (Unlimited)",
        "planCode": plan.code if plan else None,
        "subscriptionStatus": effective_status,
        "rawSubscriptionStatus": raw_status,
        "startsAt": starts_at,
        "endsAt": ends_at,
        "daysRemaining": days_remaining,
        "isExpired": is_expired,
        "includedModules": (plan.included_modules or []) if plan else [],
        "moduleOverrides": overrides,
        "effectiveModules": enabled_map,
    }
