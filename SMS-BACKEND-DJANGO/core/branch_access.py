from rest_framework.exceptions import PermissionDenied


def get_request_school(request):
    return getattr(request, "school", None) or getattr(getattr(request, "user", None), "school", None)


def is_user_branch_restricted(request) -> bool:
    if getattr(request, "api_key_branch_id", None):
        return True
    user = getattr(request, "user", None)
    if not user or not getattr(user, "is_authenticated", False):
        return False
    if getattr(user, "role", None) == "platformadmin":
        return False
    return getattr(user, "branch_id", None) is not None


def get_enforced_branch_id(request) -> str | None:
    api_bid = getattr(request, "api_key_branch_id", None)
    if api_bid:
        return str(api_bid)
    if is_user_branch_restricted(request):
        return str(request.user.branch_id)
    return None


def get_effective_branch_id(request) -> str | None:
    enforced = get_enforced_branch_id(request)
    if enforced:
        return enforced

    school = get_request_school(request)
    if not school:
        return None

    raw = ""
    if hasattr(request, "query_params"):
        raw = (request.query_params.get("branchId") or "").strip()
    if not raw:
        raw = (request.META.get("HTTP_X_BRANCH_ID") or "").strip()

    if raw and raw.lower() not in ("all", "none", "null", "undefined"):
        from apps.platform.models_enterprise import Branch

        try:
            if Branch.objects.filter(id=raw, school=school).exists():
                return raw
        except Exception:
            return None
    return None


def filter_queryset_by_branch(qs, request, field_name: str = "branch_id"):
    bid = get_effective_branch_id(request)
    if bid:
        return qs.filter(**{field_name: bid})
    return qs


def can_access_record_branch(request, record_branch_id) -> bool:
    enforced = get_enforced_branch_id(request)
    if not enforced:
        return True
    return str(record_branch_id or "") == str(enforced)


def resolve_branch_for_write(request, raw_branch_id=None, explicit_key_present: bool = False):
    from apps.platform.models_enterprise import Branch

    school = get_request_school(request)
    enforced = get_enforced_branch_id(request)
    val = None if raw_branch_id in (None, "", "all", "none", "null", "undefined") else str(raw_branch_id).strip()

    if enforced:
        if val and val != enforced:
            raise PermissionDenied("Access denied: You are restricted to your assigned branch.")
        return Branch.objects.filter(id=enforced, school=school).first()

    if val:
        try:
            b = Branch.objects.filter(id=val, school=school).first()
        except Exception:
            raise ValueError("Invalid branch selected.")
        if not b:
            raise ValueError("Selected branch not found in your school.")
        return b

    if explicit_key_present:
        return None
    return None
