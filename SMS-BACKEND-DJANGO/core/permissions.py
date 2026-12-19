from rest_framework.permissions import BasePermission


class IsRole(BasePermission):
    """Allow only users whose role is in `roles`."""

    def __init__(self, *roles):
        self.roles = roles

    def has_permission(self, request, view):
        user = getattr(request, "user", None)
        if not user or not user.is_authenticated:
            return False
        if user.role not in self.roles:
            self.message = "Access denied. Required: " + ", ".join(self.roles)
            return False
        return True


def is_role(*roles):
    class _RolePerm(IsRole):
        def __init__(self):
            super().__init__(*roles)

    _RolePerm.__name__ = f"IsRole_{'_'.join(roles)}"
    return _RolePerm


class HasTeacherPerm(BasePermission):
    """Admin always passes; teachers must have the given boolean permission."""

    def __init__(self, perm_key: str):
        self.perm_key = perm_key

    def has_permission(self, request, view):
        user = getattr(request, "user", None)
        if not user or not user.is_authenticated:
            return False
        if user.role == "schooladmin" or (user.role == "librarian" and self.perm_key == "canManageLibrary"):
            return True
        if user.role == "teacher":
            from apps.accounts.models import PERMISSION_KEY_TO_FIELD

            profile = getattr(user, "teacher_profile", None)
            perms = getattr(profile, "permissions", None) if profile else None
            field_name = PERMISSION_KEY_TO_FIELD.get(self.perm_key, self.perm_key)
            if perms and getattr(perms, field_name, False):
                return True
        self.message = f"Permission denied: {self.perm_key}"
        return False


def has_teacher_perm(perm_key: str):
    class _TeacherPerm(HasTeacherPerm):
        def __init__(self):
            super().__init__(perm_key)

    _TeacherPerm.__name__ = f"HasTeacherPerm_{perm_key}"
    return _TeacherPerm


class RequiresModule(BasePermission):
    """Ensure the tenant has the given module enabled in SchoolSettings."""

    def __init__(self, module_key: str):
        self.module_key = module_key

    def has_permission(self, request, view):
        school = getattr(request, "school", None)
        if not school:
            return True
        from core.limits import check_module_access

        allowed, msg = check_module_access(school, self.module_key)
        if not allowed:
            self.message = msg or f"Module '{self.module_key}' is disabled for this school."
            return False
        return True


def requires_module(module_key: str):
    class _ModulePerm(RequiresModule):
        def __init__(self):
            super().__init__(module_key)

    _ModulePerm.__name__ = f"RequiresModule_{module_key}"
    return _ModulePerm
