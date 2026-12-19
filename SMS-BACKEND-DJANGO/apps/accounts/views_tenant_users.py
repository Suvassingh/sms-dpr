from django.db import transaction
from django.db.models import Q
from rest_framework.decorators import api_view, permission_classes
from rest_framework.views import APIView
from apps.accounts.models import (
    ParentProfile,
    StudentProfile,
    TeacherPermission,
    TeacherProfile,
    User,
)
from core.audit import log_audit
from core.branch_access import can_access_record_branch, filter_queryset_by_branch, resolve_branch_for_write
from core.limits import check_staff_limit, check_student_limit
from core.mail import send_credentials_mail
from core.permissions import is_role
from core.responses import fail, ok
from core.sequences import generate_password, generate_student_id, generate_teacher_id


def _serialize_tenant_user(u: User) -> dict:
    code = ""
    details = ""
    tp = getattr(u, "teacher_profile", None)
    sp = getattr(u, "student_profile", None)
    if tp:
        code = tp.teacher_id
        details = tp.designation or "Teacher"
    elif sp:
        code = sp.student_id
        details = f"Class {sp.class_name}-{sp.section}".strip("-")
    return {
        "_id": str(u.id),
        "id": str(u.id),
        "name": u.name,
        "email": u.email or "",
        "phone": u.phone or "",
        "role": u.role,
        "code": code,
        "details": details,
        "branchId": str(u.branch_id) if u.branch_id else None,
        "branchName": u.branch.name if (u.branch_id and u.branch) else "",
        "isBranchRestricted": bool(u.branch_id),
        "isActive": u.is_active,
        "isVerified": u.is_verified,
        "createdAt": u.created_at.isoformat() if u.created_at else None,
    }


class TenantUserListCreateView(APIView):
    permission_classes = [is_role("schooladmin")]

    def get(self, request):
        all_qs = User.objects.filter(school=request.school).select_related(
            "branch", "teacher_profile", "student_profile", "parent_profile"
        ).order_by("-created_at")
        all_qs = filter_queryset_by_branch(all_qs, request, "branch_id")

        # Role summary across the whole school
        all_users = list(all_qs)
        by_role: dict[str, int] = {}
        active_count = 0
        for u in all_users:
            by_role[u.role] = by_role.get(u.role, 0) + 1
            if u.is_active:
                active_count += 1

        qs = all_qs
        role_filter = (request.query_params.get("role") or "").strip().lower()
        if role_filter and role_filter != "all":
            qs = qs.filter(role=role_filter)
        status_filter = (request.query_params.get("status") or "").strip().lower()
        if status_filter == "active":
            qs = qs.filter(is_active=True)
        elif status_filter == "inactive":
            qs = qs.filter(is_active=False)
        search = (request.query_params.get("search") or "").strip()
        if search:
            qs = qs.filter(
                Q(name__icontains=search)
                | Q(email__icontains=search)
                | Q(phone__icontains=search)
            )

        items = [_serialize_tenant_user(u) for u in qs[:200]]
        return ok(
            data=items,
            count=len(items),
            summary={
                "total": len(all_users),
                "active": active_count,
                "inactive": len(all_users) - active_count,
                "byRole": by_role,
            },
        )

    def post(self, request):
        name = (request.data.get("name") or "").strip()
        email = (request.data.get("email") or "").strip().lower() or None
        phone = (request.data.get("phone") or "").strip()
        role = (request.data.get("role") or "teacher").strip().lower()
        password = (request.data.get("password") or "").strip()

        allowed_roles = ("teacher", "accountant", "receptionist", "librarian", "student", "parent")
        if role not in allowed_roles:
            return fail(f"Invalid role. Allowed: {', '.join(allowed_roles)}.", 400)
        if not name:
            return fail("Name is required.", 400)
        if role != "student" and not email:
            return fail("Email is required for staff and parent accounts.", 400)
        if password and len(password) < 6:
            return fail("Password must be at least 6 characters.", 400)

        if role == "student":
            allowed, msg = check_student_limit(request.school, 1)
        elif role in ("teacher", "accountant", "receptionist", "librarian"):
            allowed, msg = check_staff_limit(request.school, 1)
        else:
            allowed, msg = True, None
        if not allowed:
            return fail(msg, 403)

        if email and User.objects.filter(email=email, role=role).exists():
            return fail(f"A {role} account with this email already exists.", 400)

        try:
            branch = resolve_branch_for_write(
                request,
                request.data.get("branchId"),
                explicit_key_present=("branchId" in request.data),
            )
        except ValueError as exc:
            return fail(str(exc), 400)

        plain_pwd = password or generate_password()
        with transaction.atomic():
            u = User.objects.create_user(
                email=email,
                password=plain_pwd,
                name=name,
                phone=phone,
                role=role,
                school=request.school,
                branch=branch,
                is_verified=True,
                is_active=True,
            )
            code = ""
            if role == "teacher":
                code = generate_teacher_id(request.school)
                tp = TeacherProfile.objects.create(
                    id=u.id,
                    user=u,
                    school=request.school,
                    branch=branch,
                    teacher_id=code,
                    designation=request.data.get("designation") or "Teacher",
                )
                TeacherPermission.objects.create(teacher=tp, school=request.school)
            elif role == "student":
                code = generate_student_id(request.school)
                StudentProfile.objects.create(
                    id=u.id,
                    user=u,
                    school=request.school,
                    branch=branch,
                    student_id=code,
                    class_name=(request.data.get("studentClass") or "10").strip(),
                    section=(request.data.get("section") or "A").strip().upper(),
                )
            elif role == "parent":
                ParentProfile.objects.create(id=u.id, user=u, school=request.school)

        if email:
            send_credentials_mail(email, name, code or email, email, plain_pwd)
        log_audit(request, "tenant_user.created", "User", str(u.id), {"role": role, "email": email or ""})
        return ok(data=_serialize_tenant_user(u), message="User created.", status_code=201)


class TenantUserDetailView(APIView):
    permission_classes = [is_role("schooladmin")]

    def put(self, request, pk):
        u = User.objects.select_related("branch").filter(id=pk, school=request.school).first()
        if not u:
            return fail("User not found.", 404)
        if not can_access_record_branch(request, u.branch_id):
            return fail("Access denied: User belongs to another branch.", 403)

        if "name" in request.data and (request.data["name"] or "").strip():
            u.name = request.data["name"].strip()
        if "phone" in request.data and request.data["phone"] is not None:
            u.phone = str(request.data["phone"]).strip()

        new_role = (request.data.get("role") or "").strip().lower()
        if new_role and new_role != u.role:
            staff_switchable = ("accountant", "receptionist", "librarian")
            if u.role in staff_switchable and new_role in staff_switchable:
                u.role = new_role
            else:
                return fail("Changing to/from this role is not supported here.", 400)

        if "email" in request.data:
            new_email = (request.data["email"] or "").strip().lower() or None
            if new_email and User.objects.filter(email=new_email, role=u.role).exclude(id=u.id).exists():
                return fail(f"A {u.role} account with this email already exists.", 400)
            u.email = new_email

        if "isActive" in request.data:
            want_active = bool(request.data["isActive"])
            if str(u.id) == str(request.user.id) and not want_active:
                return fail("Cannot deactivate your own admin account.", 400)
            u.is_active = want_active

        if "password" in request.data:
            new_pwd = (request.data.get("password") or "").strip()
            if new_pwd:
                if len(new_pwd) < 6:
                    return fail("Password must be at least 6 characters.", 400)
                u.set_password(new_pwd)

        if "branchId" in request.data:
            try:
                branch = resolve_branch_for_write(request, request.data.get("branchId"), explicit_key_present=True)
            except ValueError as exc:
                return fail(str(exc), 400)
            u.branch = branch
            TeacherProfile.objects.filter(user=u).update(branch=branch)
            StudentProfile.objects.filter(user=u).update(branch=branch)

        u.save()
        log_audit(request, "tenant_user.updated", "User", str(u.id), {"role": u.role, "isActive": u.is_active, "branchId": str(u.branch_id) if u.branch_id else None})
        return ok(data=_serialize_tenant_user(u), message="User updated.")

    def delete(self, request, pk):
        u = User.objects.filter(id=pk, school=request.school).first()
        if not u:
            return fail("User not found.", 404)
        if not can_access_record_branch(request, u.branch_id):
            return fail("Access denied: User belongs to another branch.", 403)
        if str(u.id) == str(request.user.id):
            return fail("Cannot delete your own admin account.", 400)
        info = {"role": u.role, "email": u.email or ""}
        u.delete()
        log_audit(request, "tenant_user.deleted", "User", str(pk), info)
        return ok(message="User deleted.")


@api_view(["PATCH"])
@permission_classes([is_role("schooladmin")])
def toggle_tenant_user_status(request, pk):
    u = User.objects.filter(id=pk, school=request.school).first()
    if not u:
        return fail("User not found.", 404)
    if str(u.id) == str(request.user.id):
        return fail("Cannot deactivate your own admin account.", 400)
    if "isActive" in request.data:
        u.is_active = bool(request.data["isActive"])
    else:
        u.is_active = not u.is_active
    u.save(update_fields=["is_active"])
    log_audit(request, "tenant_user.status_changed", "User", str(u.id), {"isActive": u.is_active})
    return ok(data=_serialize_tenant_user(u), message=f"User {'activated' if u.is_active else 'deactivated'}.")
