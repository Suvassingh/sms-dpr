import threading
from django.db.models.signals import post_delete, post_save
from apps.accounts.models import AuditLog

_thread_locals = threading.local()


def set_current_request(request):
    _thread_locals.request = request


def get_current_request():
    return getattr(_thread_locals, "request", None)


class AuditRequestMiddleware:
    """Store current HTTP request in thread-local storage for automatic signal audit logging."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        set_current_request(request)
        try:
            return self.get_response(request)
        finally:
            set_current_request(None)


def _get_client_ip(request):
    if not request:
        return None
    xff = request.META.get("HTTP_X_FORWARDED_FOR")
    if xff:
        return xff.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def log_audit(request, action: str, entity_type: str, entity_id: str = "", changes: dict | None = None):
    school = getattr(request, "school", None)
    user = getattr(request, "user", None)
    if not school and user and getattr(user, "is_authenticated", False):
        school = getattr(user, "school", None)
    if not school:
        return None

    eid = str(entity_id or "")
    auto_map = getattr(request, "_auto_audit_map", None)
    if isinstance(auto_map, dict) and eid and (entity_type, eid) in auto_map:
        existing = auto_map[(entity_type, eid)]
        existing.action = action
        if changes:
            merged = dict(existing.changes or {})
            merged.update(changes)
            existing.changes = merged
        existing.save(update_fields=["action", "changes"])
        return existing

    entry = AuditLog.objects.create(
        school=school,
        actor=user if user and user.is_authenticated else None,
        actor_name=getattr(user, "name", "") if user and user.is_authenticated else "",
        actor_role=getattr(user, "role", "") if user and user.is_authenticated else "",
        action=action,
        entity_type=entity_type,
        entity_id=eid,
        changes=changes or {},
        ip_address=_get_client_ip(request),
    )
    if isinstance(auto_map, dict) and eid:
        auto_map[(entity_type, eid)] = entry
    return entry


AUDITED_MODEL_NAMES = {
    "User",
    "StudentProfile",
    "TeacherProfile",
    "SchoolClass",
    "CustomRole",
    "UserInvitation",
    "StudentDocument",
    "StudentTransfer",
    "FeeStructure",
    "FeePayment",
    "Concession",
    "Exam",
    "Result",
    "Book",
    "BookIssue",
    "BookCategory",
    "Homework",
    "Notice",
    "StudyMaterial",
    "StaffProfile",
    "LeaveRequest",
    "PayrollRun",
}

IGNORED_UPDATE_FIELDS = {
    frozenset({"last_login"}),
    frozenset({"reset_otp", "reset_otp_expire"}),
    frozenset({"otp", "otp_expire"}),
    frozenset({"downloads"}),
    frozenset({"file_url", "file_public_id"}),
    frozenset({"available_copies"}),
}


def _extract_summary(instance) -> dict:
    summary = {}
    for attr in ("name", "title", "email", "role", "status", "student_id", "teacher_id", "receipt_number", "amount"):
        val = getattr(instance, attr, None)
        if val not in (None, ""):
            summary[attr] = str(val)
    return summary


def _on_model_saved(sender, instance, created, update_fields=None, **kwargs):
    model_name = sender.__name__
    if model_name not in AUDITED_MODEL_NAMES or model_name == "AuditLog":
        return
    if not created and update_fields and frozenset(update_fields) in IGNORED_UPDATE_FIELDS:
        return

    req = get_current_request()
    if not req:
        return
    user = getattr(req, "user", None)
    if not user or not getattr(user, "is_authenticated", False):
        return
    school = getattr(req, "school", None) or getattr(instance, "school", None) or getattr(user, "school", None)
    if not school:
        return

    eid = str(getattr(instance, "pk", "") or "")
    if not hasattr(req, "_auto_audit_map"):
        req._auto_audit_map = {}
    if (model_name, eid) in req._auto_audit_map:
        return

    verb = "created" if created else "updated"
    action = f"{model_name.lower()}.{verb}"
    entry = AuditLog.objects.create(
        school=school,
        actor=user,
        actor_name=getattr(user, "name", "") or "",
        actor_role=getattr(user, "role", "") or "",
        action=action,
        entity_type=model_name,
        entity_id=eid,
        changes=_extract_summary(instance),
        ip_address=_get_client_ip(req),
    )
    req._auto_audit_map[(model_name, eid)] = entry


def _on_model_deleted(sender, instance, **kwargs):
    model_name = sender.__name__
    if model_name not in AUDITED_MODEL_NAMES or model_name == "AuditLog":
        return

    req = get_current_request()
    if not req:
        return
    user = getattr(req, "user", None)
    if not user or not getattr(user, "is_authenticated", False):
        return
    school = getattr(req, "school", None) or getattr(instance, "school", None) or getattr(user, "school", None)
    if not school:
        return

    eid = str(getattr(instance, "pk", "") or "")
    AuditLog.objects.create(
        school=school,
        actor=user,
        actor_name=getattr(user, "name", "") or "",
        actor_role=getattr(user, "role", "") or "",
        action=f"{model_name.lower()}.deleted",
        entity_type=model_name,
        entity_id=eid,
        changes=_extract_summary(instance),
        ip_address=_get_client_ip(req),
    )


_signals_connected = False


def connect_audit_signals():
    global _signals_connected
    if _signals_connected:
        return
    post_save.connect(_on_model_saved, dispatch_uid="sms_audit_post_save")
    post_delete.connect(_on_model_deleted, dispatch_uid="sms_audit_post_delete")
    _signals_connected = True
