from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView
from apps.accounts.models import PERMISSION_KEYS, TeacherPermission, TeacherProfile
from core.permissions import is_role
from core.responses import fail, ok


def _serialize_perm_record(teacher_id: str, perms_obj: TeacherPermission | None) -> dict:
    if not perms_obj:
        return {
            "teacher": str(teacher_id),
            "permissions": [],
            "assignedBy": None,
            "updatedAt": None,
        }
    return {
        "_id": str(perms_obj.id),
        "id": str(perms_obj.id),
        "teacher": str(teacher_id),
        "school": str(perms_obj.school_id),
        "permissions": perms_obj.to_key_list(),
        "assignedBy": str(perms_obj.assigned_by_id) if perms_obj.assigned_by_id else None,
        "updatedAt": perms_obj.updated_at.isoformat() if perms_obj.updated_at else None,
    }


class PermissionListView(APIView):
    permission_classes = [is_role("schooladmin")]

    def get(self, request):
        teachers = (
            TeacherProfile.objects.filter(school=request.school)
            .select_related("user", "permissions")
            .order_by("user__name")
        )
        data = []
        for t in teachers:
            perms_obj = getattr(t, "permissions", None)
            data.append(
                {
                    "teacher": {
                        "_id": str(t.user_id),
                        "id": str(t.user_id),
                        "name": t.user.name,
                        "email": t.user.email,
                        "teacherId": t.teacher_id,
                    },
                    "permissions": perms_obj.to_key_list() if perms_obj else [],
                }
            )
        return ok(data=data)


class PermissionDetailView(APIView):
    def get_permissions(self):
        if self.request.method == "POST":
            return [is_role("schooladmin")()]
        return [IsAuthenticated()]

    def get(self, request, teacher_id):
        if request.user.role == "teacher":
            if str(request.user.id) != str(teacher_id):
                return fail("Access denied.", 403)
            teacher = TeacherProfile.objects.select_related("permissions").filter(user_id=teacher_id).first()
        else:
            teacher = (
                TeacherProfile.objects.select_related("permissions")
                .filter(user_id=teacher_id, school=request.school)
                .first()
            )
            if not teacher:
                return fail("Teacher not found.", 404)

        perms_obj = getattr(teacher, "permissions", None) if teacher else None
        return ok(data=_serialize_perm_record(teacher_id, perms_obj))

    def post(self, request, teacher_id):
        permissions = request.data.get("permissions")
        if not isinstance(permissions, list):
            return fail("permissions must be an array.", 400)

        invalid = [k for k in permissions if k not in PERMISSION_KEYS]
        if invalid:
            return fail("Invalid permission keys: " + ", ".join(invalid), 400)

        teacher = TeacherProfile.objects.filter(user_id=teacher_id, school=request.school).first()
        if not teacher:
            return fail("Teacher not found.", 404)

        perms_obj, _ = TeacherPermission.objects.get_or_create(teacher=teacher, defaults={"school": request.school})
        perms_obj.set_from_key_list(permissions)
        perms_obj.assigned_by = request.user
        perms_obj.save()

        return ok(data=_serialize_perm_record(teacher_id, perms_obj), message="Permissions updated.")
