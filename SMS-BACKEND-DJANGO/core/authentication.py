from datetime import datetime, timedelta, timezone
import jwt
from django.conf import settings
from django.contrib.auth import get_user_model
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
            user = User.objects.select_related("school").get(id=user_id, role=role)
        except User.DoesNotExist:
            raise AuthenticationFailed("User not found.")

        if not user.is_active:
            raise PermissionDenied("Account deactivated.")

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
