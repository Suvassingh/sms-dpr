from datetime import datetime, timedelta, timezone
import hashlib
import jwt
from django.conf import settings
from django.contrib.auth import get_user_model
from django.db.models import F
from django.utils import timezone as dj_timezone
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed, PermissionDenied
from core.audit import set_current_request
from core.limits import check_path_module_access, check_subscription_active


SUBSCRIPTION_READONLY_ALLOWED_PATHS = {
    "/api/school/config",
    "/api/school/config/",
    "/api/auth/profile",
    "/api/auth/profile/",
    "/api/admin/profile",
    "/api/admin/profile/",
    "/api/admin/settings",
    "/api/admin/settings/",
}


def generate_token(user) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "id": str(user.id),
        "role": user.role,
        "schoolId": str(user.school_id) if user.school_id else "",
        "iat": now,
        "exp": now + timedelta(days=settings.JWT_EXPIRES_DAYS),
    }
    return jwt.encode(payload, settings.JWT_SECRET, algorithm="HS256")


class JWTAuthentication(BaseAuthentication):
    keyword = "Bearer"

    def authenticate(self, request):
        auth_header = request.META.get("HTTP_AUTHORIZATION", "")
        if not auth_header:
            return None

        if not auth_header.startswith("Bearer "):
            return None

        token = auth_header.split(" ", 1)[1].strip()
        if not token:
            raise AuthenticationFailed("Not authorized. No token.")
        if token.startswith("sms_"):
            return None

        try:
            decoded = jwt.decode(token, settings.JWT_SECRET, algorithms=["HS256"])
        except jwt.PyJWTError:
            raise AuthenticationFailed("Invalid token.")

        user_id = decoded.get("id")
        role = decoded.get("role")
        if not user_id or not role:
            raise AuthenticationFailed("Invalid token.")

        User = get_user_model()
        try:
            user = User.objects.select_related("school", "branch").get(id=user_id, role=role)
        except User.DoesNotExist:
            raise AuthenticationFailed("User not found.")

        if not user.is_active:
            raise PermissionDenied("Account deactivated.")

        if user.school and user.school.status == "pending_review":
            raise PermissionDenied("Your school registration is pending approval by Platform Admin.")

        if user.school and user.school.status in ("suspended", "deactivated"):
            raise PermissionDenied("School subscription suspended or deactivated.")

        # Attach convenience attributes matching Node's req.userRole / req.schoolId
        request.user_role = user.role
        request.school = user.school
        request.school_id = user.school_id
        try:
            request._request.user = user
            request._request.school = user.school
            set_current_request(request._request)
        except Exception:
            set_current_request(request)

        # Enforce subscription status & module gating for tenant users
        if user.school and user.role != "platformadmin":
            ok_sub, sub_msg = check_subscription_active(user.school)
            if not ok_sub:
                if not (request.method == "GET" and request.path in SUBSCRIPTION_READONLY_ALLOWED_PATHS):
                    raise PermissionDenied(sub_msg)
            else:
                ok_mod, mod_msg = check_path_module_access(user.school, request.path)
                if not ok_mod:
                    raise PermissionDenied(mod_msg)

        return (user, token)

    def authenticate_header(self, request):
        return self.keyword


class TenantAPIKeyAuthentication(BaseAuthentication):
    keyword = "Api-Key"

    @staticmethod
    def _extract_raw_key(request) -> str:
        x_api_key = (request.META.get("HTTP_X_API_KEY") or "").strip()
        if x_api_key:
            return x_api_key
        auth_header = (request.META.get("HTTP_AUTHORIZATION") or "").strip()
        if auth_header.startswith("Api-Key "):
            return auth_header.split(" ", 1)[1].strip()
        if auth_header.startswith("Bearer sms_"):
            return auth_header.split(" ", 1)[1].strip()
        return ""

    @staticmethod
    def _client_ip(request) -> str:
        xff = (request.META.get("HTTP_X_FORWARDED_FOR") or "").strip()
        if xff:
            return xff.split(",")[0].strip()
        return (request.META.get("REMOTE_ADDR") or "").strip()

    def authenticate(self, request):
        raw_key = self._extract_raw_key(request)
        if not raw_key:
            return None

        from apps.platform.models_enterprise import TenantAPIKey

        key_hash = hashlib.sha256(raw_key.encode()).hexdigest()
        key = (
            TenantAPIKey.objects.select_related("school", "created_by", "branch")
            .filter(key_hash=key_hash)
            .first()
        )
        if not key:
            raise AuthenticationFailed("Invalid API key.")
        if not key.is_active:
            raise PermissionDenied("API key has been deactivated or revoked.")
        if key.expires_at and key.expires_at <= dj_timezone.now():
            raise PermissionDenied("API key has expired.")

        if (key.allowed_ips or "").strip():
            allowed_list = [ip.strip() for ip in key.allowed_ips.split(",") if ip.strip()]
            client_ip = self._client_ip(request)
            if allowed_list and client_ip not in allowed_list:
                raise PermissionDenied("IP address not authorized for this API key.")

        school = key.school
        if not school:
            raise AuthenticationFailed("Invalid API key tenant.")
        if school.status == "pending_review":
            raise PermissionDenied("Your school registration is pending approval by Platform Admin.")
        if school.status in ("suspended", "deactivated"):
            raise PermissionDenied("School subscription suspended or deactivated.")

        ok_sub, sub_msg = check_subscription_active(school)
        if not ok_sub:
            raise PermissionDenied(sub_msg)
        ok_mod, mod_msg = check_path_module_access(school, request.path)
        if not ok_mod:
            raise PermissionDenied(mod_msg)

        # Privilege escalation guard: API keys cannot manage keys or tenant users
        path_lower = (request.path or "").lower()
        if "/api/admin/api-keys" in path_lower or (
            request.method in ("POST", "PUT", "PATCH", "DELETE")
            and ("/api/admin/users" in path_lower or "/api/users/" in path_lower or "/api/admin/invitations" in path_lower)
        ):
            raise PermissionDenied("API keys cannot manage tenant users or API keys.")

        User = get_user_model()
        auth_user = key.created_by if (key.created_by and key.created_by.is_active) else None
        if not auth_user:
            auth_user = (
                User.objects.select_related("school", "branch")
                .filter(school=school, role="schooladmin", is_active=True)
                .order_by("created_at")
                .first()
            )
        if not auth_user:
            raise AuthenticationFailed("No active tenant user for API key.")

        TenantAPIKey.objects.filter(pk=key.pk).update(
            last_used_at=dj_timezone.now(),
            request_count=F("request_count") + 1,
        )

        request.school = school
        request.school_id = school.id
        request.user_role = auth_user.role
        request.api_key = key
        request.api_scopes = list(key.scopes) if key.scopes else ["*"]
        request.api_key_branch_id = str(key.branch_id) if key.branch_id else None

        try:
            request._request.user = auth_user
            request._request.school = school
            set_current_request(request._request)
        except Exception:
            set_current_request(request)

        return (auth_user, key)

    def authenticate_header(self, request):
        return self.keyword
