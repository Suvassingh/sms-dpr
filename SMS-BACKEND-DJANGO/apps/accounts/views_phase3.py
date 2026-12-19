import csv
import io
import uuid
from datetime import timedelta
from django.conf import settings
from django.db import transaction
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.views import APIView
from apps.accounts.models import (
    CustomRole,
    ParentProfile,
    SchoolClass,
    StudentCategory,
    StudentDocument,
    StudentProfile,
    StudentTransfer,
    TeacherPermission,
    TeacherProfile,
    User,
    UserInvitation,
)
from apps.accounts.serializers import serialize_any_user, serialize_parent
from core.audit import log_audit
from core.branch_access import resolve_branch_for_write
from core.limits import check_staff_limit, check_storage_limit, check_student_limit
from core.mail import send_credentials_mail, send_invitation_mail
from core.permissions import is_role
from core.responses import fail, ok
from core.sequences import generate_password, generate_student_id, generate_teacher_id


# ── PROFILE UPDATE (ANY ROLE) ────────────────────────────────────────────
@api_view(["PUT"])
@permission_classes([IsAuthenticated])
def update_my_profile(request):
    user = request.user
    for body_key, field in [("name", "name"), ("phone", "phone"), ("photo", "photo")]:
        if body_key in request.data and request.data[body_key] is not None:
            setattr(user, field, request.data[body_key])
    user.save()
    return ok(data=serialize_any_user(user), message="Profile updated.")


# ── CUSTOM ROLES ─────────────────────────────────────────────────────────
class CustomRoleListCreateView(APIView):
    permission_classes = [is_role("schooladmin")]

    def get(self, request):
        roles = CustomRole.objects.filter(school=request.school).order_by("name")
        return ok(data=[{"_id": str(r.id), "id": str(r.id), "name": r.name, "permissions": r.permissions} for r in roles])

    def post(self, request):
        name = (request.data.get("name") or "").strip()
        if not name:
            return fail("Role name required.", 400)
        if CustomRole.objects.filter(school=request.school, name=name).exists():
            return fail("Role already exists.", 400)
        r = CustomRole.objects.create(school=request.school, name=name, permissions=request.data.get("permissions") or [])
        return ok(data={"_id": str(r.id), "name": r.name, "permissions": r.permissions}, message="Role created.", status_code=201)


class CustomRoleDetailView(APIView):
    permission_classes = [is_role("schooladmin")]

    def put(self, request, pk):
        role = CustomRole.objects.filter(id=pk, school=request.school).first()
        if not role:
            return fail("Role not found.", 404)
        name = (request.data.get("name") or "").strip()
        if name:
            if CustomRole.objects.filter(school=request.school, name=name).exclude(id=role.id).exists():
                return fail("Role already exists.", 400)
            role.name = name
        if "permissions" in request.data and isinstance(request.data["permissions"], list):
            role.permissions = request.data["permissions"]
        role.save()
        log_audit(request, "role.updated", "CustomRole", str(role.id), {"name": role.name})
        return ok(data={"_id": str(role.id), "id": str(role.id), "name": role.name, "permissions": role.permissions}, message="Role updated.")

    def delete(self, request, pk):
        role = CustomRole.objects.filter(id=pk, school=request.school).first()
        if not role:
            return fail("Role not found.", 404)
        name = role.name
        role.delete()
        log_audit(request, "role.deleted", "CustomRole", str(pk), {"name": name})
        return ok(message="Role deleted.")


# ── USER INVITATIONS ─────────────────────────────────────────────────────
def _resolve_client_base_url(request) -> str:
    configured = (getattr(settings, "CLIENT_URL", "") or "").strip().rstrip("/")
    if configured and "localhost" not in configured and "127.0.0.1" not in configured:
        return configured
    origin = (request.META.get("HTTP_ORIGIN") or "").strip().rstrip("/")
    if origin:
        return origin
    try:
        proto = (request.META.get("HTTP_X_FORWARDED_PROTO") or request.scheme or "http").split(",")[0].strip()
        host = (request.META.get("HTTP_X_FORWARDED_HOST") or request.get_host() or "").split(",")[0].strip()
        if host and not host.startswith("testserver"):
            return f"{proto}://{host}"
    except Exception:
        pass
    return configured or "http://localhost:8080"


def _serialize_invitation(inv: UserInvitation, client_url: str = "") -> dict:
    base = (client_url or getattr(settings, "CLIENT_URL", "http://localhost:8080")).rstrip("/")
    return {
        "_id": str(inv.id),
        "id": str(inv.id),
        "name": inv.name,
        "email": inv.email,
        "role": inv.role,
        "branchId": str(inv.branch_id) if inv.branch_id else None,
        "branchName": inv.branch.name if (inv.branch_id and inv.branch) else "",
        "token": inv.token,
        "inviteUrl": f"{base}/accept-invite?token={inv.token}",
        "expiresAt": inv.expires_at.isoformat() if inv.expires_at else None,
        "acceptedAt": inv.accepted_at.isoformat() if inv.accepted_at else None,
        "status": "accepted" if inv.accepted_at else ("expired" if inv.expires_at < timezone.now() else "pending"),
        "createdAt": inv.created_at.isoformat() if inv.created_at else None,
    }


@api_view(["GET", "POST"])
@permission_classes([is_role("schooladmin")])
def create_invitation(request):
    origin = _resolve_client_base_url(request)
    if request.method == "GET":
        invs = UserInvitation.objects.filter(school=request.school).select_related("branch").order_by("-created_at")[:100]
        return ok(data=[_serialize_invitation(i, origin) for i in invs])

    email = (request.data.get("email") or "").strip().lower()
    name = (request.data.get("name") or "").strip()
    role = (request.data.get("role") or "teacher").strip().lower()
    if not email or not name:
        return fail("email and name are required.", 400)
    if role not in ("teacher", "student", "accountant", "receptionist", "librarian", "parent"):
        return fail("Invalid role for invitation.", 400)

    if role == "student":
        allowed, msg = check_student_limit(request.school, 1)
    elif role in ("teacher", "accountant", "receptionist", "librarian"):
        allowed, msg = check_staff_limit(request.school, 1)
    else:
        allowed, msg = True, None
    if not allowed:
        return fail(msg, 403)

    if User.objects.filter(email=email, role=role, school=request.school).exists():
        return fail(f"A {role} with this email already exists.", 400)

    try:
        branch = resolve_branch_for_write(
            request,
            request.data.get("branchId"),
            explicit_key_present=("branchId" in request.data),
        )
    except ValueError as exc:
        return fail(str(exc), 400)

    token = uuid.uuid4().hex
    inv = UserInvitation.objects.create(
        school=request.school,
        email=email,
        name=name,
        role=role,
        branch=branch,
        token=token,
        expires_at=timezone.now() + timedelta(days=7),
    )
    data = _serialize_invitation(inv, origin)
    send_invitation_mail(email, name, request.school.school_name, role, data["inviteUrl"])
    log_audit(request, "user.invited", "UserInvitation", str(inv.id), {"email": email, "role": role})
    return ok(
        data=data,
        message="Invitation sent.",
        status_code=201,
    )


@api_view(["DELETE"])
@permission_classes([is_role("schooladmin")])
def delete_invitation(request, pk):
    inv = UserInvitation.objects.filter(id=pk, school=request.school).first()
    if not inv:
        return fail("Invitation not found.", 404)
    inv.delete()
    log_audit(request, "user.invitation_revoked", "UserInvitation", str(pk))
    return ok(message="Invitation revoked.")


@api_view(["POST"])
@permission_classes([AllowAny])
def accept_invitation(request):
    token = (request.data.get("token") or "").strip()
    password = request.data.get("password") or ""
    if not token or len(password) < 6:
        return fail("Valid token and password (min 6 chars) required.", 400)
    inv = UserInvitation.objects.select_related("school").filter(token=token, accepted_at__isnull=True).first()
    if not inv or inv.expires_at < timezone.now():
        return fail("Invalid or expired invitation.", 400)
    if User.objects.filter(email=inv.email, role=inv.role).exists():
        return fail("User already exists.", 400)

    if inv.role == "student":
        allowed, msg = check_student_limit(inv.school, 1)
    elif inv.role in ("teacher", "accountant", "receptionist", "librarian"):
        allowed, msg = check_staff_limit(inv.school, 1)
    else:
        allowed, msg = True, None
    if not allowed:
        return fail(msg, 403)

    with transaction.atomic():
        u = User.objects.create_user(
            email=inv.email,
            password=password,
            name=inv.name,
            role=inv.role,
            school=inv.school,
            branch=inv.branch,
            is_verified=True,
        )
        if inv.role == "teacher":
            tp = TeacherProfile.objects.create(id=u.id, user=u, school=inv.school, branch=inv.branch, teacher_id=generate_teacher_id(inv.school))
            TeacherPermission.objects.create(teacher=tp, school=inv.school)
        elif inv.role == "student":
            StudentProfile.objects.create(id=u.id, user=u, school=inv.school, branch=inv.branch, student_id=generate_student_id(inv.school))
        elif inv.role == "parent":
            ParentProfile.objects.get_or_create(id=u.id, user=u, school=inv.school)
        inv.accepted_at = timezone.now()
        inv.save(update_fields=["accepted_at"])
        request.school = inv.school
        request.user = u
        log_audit(request, "user.invite_accepted", "User", str(u.id), {"email": u.email, "role": u.role})
    return ok(message="Invitation accepted. You can now log in.")


def _parse_import_rows(request) -> tuple[list[dict], str | None]:
    uploaded = request.FILES.get("file")
    if uploaded:
        fname = (uploaded.name or "").lower()
        if fname.endswith(".xlsx"):
            try:
                import openpyxl

                wb = openpyxl.load_workbook(uploaded, read_only=True, data_only=True)
                ws = wb.active
                raw_rows = list(ws.iter_rows(values_only=True))
                if not raw_rows:
                    return [], "Excel file is empty."
                headers = [str(h).strip() if h is not None else "" for h in raw_rows[0]]
                rows = []
                for r in raw_rows[1:]:
                    if not r or all(cell is None or str(cell).strip() == "" for cell in r):
                        continue
                    row_dict = {}
                    for i, h in enumerate(headers):
                        if h:
                            val = r[i] if i < len(r) else ""
                            row_dict[h] = "" if val is None else str(val).strip()
                    rows.append(row_dict)
                return rows, None
            except Exception as exc:
                return [], f"Failed to parse Excel (.xlsx) file: {exc}"
        else:
            csv_text = uploaded.read().decode("utf-8-sig", errors="ignore")
    else:
        csv_text = request.data.get("csvText") or ""

    if not str(csv_text).strip():
        return [], "CSV/XLSX file or CSV text is required."

    reader = csv.DictReader(io.StringIO(str(csv_text).strip()))
    rows = []
    for r in reader:
        cleaned = {(k or "").strip(): (v or "").strip() for k, v in r.items() if k is not None}
        if any(cleaned.values()):
            rows.append(cleaned)
    return rows, None


# ── BULK USER IMPORT (CSV & XLSX) ────────────────────────────────────────
@api_view(["POST"])
@permission_classes([is_role("schooladmin")])
def bulk_import_users(request):
    role = (request.data.get("role") or "student").strip().lower()
    if role not in ("student", "teacher"):
        return fail("role must be 'student' or 'teacher'.", 400)

    dry_run_raw = request.data.get("dryRun") or request.data.get("validateOnly")
    dry_run = str(dry_run_raw).lower() in ("true", "1", "yes")

    rows, parse_err = _parse_import_rows(request)
    if parse_err:
        return fail(parse_err, 400)
    if not rows:
        return fail("No data rows found in file.", 400)

    errors: list[str] = []
    row_reports: list[dict] = []
    valid_rows: list[tuple[int, dict]] = []
    seen_emails: set[str] = set()

    for idx, row in enumerate(rows, start=2):
        name = (row.get("name") or row.get("Name") or "").strip()
        email = (row.get("email") or row.get("Email") or "").strip().lower() or None
        phone = (row.get("phone") or row.get("Phone") or "").strip()
        cls_name = (row.get("class") or row.get("Class") or "10").strip() or "10"
        sec = (row.get("section") or row.get("Section") or "A").strip().upper() or "A"
        roll_no = (row.get("rollNumber") or row.get("roll_number") or row.get("RollNumber") or "").strip()
        branch_raw = (row.get("branch") or row.get("Branch") or "").strip()

        normalized = {
            "name": name,
            "email": email or "",
            "phone": phone,
            "class": cls_name,
            "section": sec,
            "rollNumber": roll_no,
            "branch": branch_raw,
        }

        row_err = None
        if not name:
            row_err = "name missing"
        elif role == "teacher":
            if not email or "@" not in email:
                row_err = "valid email is required for teacher"
            elif email in seen_emails or User.objects.filter(email=email, role="teacher").exists():
                row_err = "invalid or duplicate teacher email"
        else:
            if email and ("@" not in email):
                row_err = "invalid student email format"
            elif email and (email in seen_emails or User.objects.filter(email=email, role="student").exists()):
                row_err = "duplicate student email"

        if row_err:
            msg = f"Row {idx}: {row_err}"
            errors.append(msg)
            row_reports.append({"row": idx, "valid": False, "error": row_err, "data": normalized})
        else:
            if email:
                seen_emails.add(email)
            valid_rows.append((idx, normalized))
            row_reports.append({"row": idx, "valid": True, "error": None, "data": normalized})

    if role == "teacher":
        allowed_limit, limit_msg = check_staff_limit(request.school, len(valid_rows))
    else:
        allowed_limit, limit_msg = check_student_limit(request.school, len(valid_rows))

    if not allowed_limit and len(valid_rows) > 0:
        if dry_run:
            return ok(
                data={
                    "dryRun": True,
                    "created": 0,
                    "totalRows": len(rows),
                    "validCount": len(valid_rows),
                    "errorCount": len(errors),
                    "quotaError": limit_msg,
                    "errors": errors + [limit_msg],
                    "rows": row_reports,
                },
                message=limit_msg,
            )
        return fail(limit_msg, 403)

    if dry_run:
        return ok(
            data={
                "dryRun": True,
                "created": 0,
                "totalRows": len(rows),
                "validCount": len(valid_rows),
                "errorCount": len(errors),
                "quotaError": None,
                "errors": errors,
                "rows": row_reports,
            },
            message=f"Validated {len(rows)} row(s): {len(valid_rows)} valid, {len(errors)} error(s).",
        )

    from apps.platform.models_enterprise import Branch

    default_branch = None
    try:
        default_branch = resolve_branch_for_write(
            request,
            request.data.get("branchId"),
            explicit_key_present=("branchId" in request.data),
        )
    except ValueError as exc:
        return fail(str(exc), 400)

    branch_lookup = {}
    if default_branch is None:
        for b in Branch.objects.filter(school=request.school):
            if b.name:
                branch_lookup[b.name.strip().lower()] = b
            if b.code:
                branch_lookup[b.code.strip().lower()] = b

    created_count = 0
    with transaction.atomic():
        for _idx, item in valid_rows:
            raw_pass = generate_password()
            email_val = item["email"] or None
            row_branch = default_branch
            if row_branch is None and item.get("branch"):
                row_branch = branch_lookup.get(item["branch"].strip().lower())
            if role == "teacher":
                u = User.objects.create_user(
                    email=email_val,
                    password=raw_pass,
                    name=item["name"],
                    phone=item["phone"],
                    role="teacher",
                    school=request.school,
                    branch=row_branch,
                    is_verified=True,
                )
                tp = TeacherProfile.objects.create(
                    id=u.id, user=u, school=request.school, branch=row_branch, teacher_id=generate_teacher_id(request.school)
                )
                TeacherPermission.objects.create(teacher=tp, school=request.school)
                if email_val:
                    send_credentials_mail(email_val, item["name"], tp.teacher_id, email_val, raw_pass)
                created_count += 1
            else:
                cls_ref = SchoolClass.objects.filter(
                    school=request.school, name=item["class"], section=item["section"]
                ).first()
                eff_branch = row_branch or (cls_ref.branch if (cls_ref and cls_ref.branch_id) else None)
                u = User.objects.create_user(
                    email=email_val,
                    password=raw_pass,
                    name=item["name"],
                    phone=item["phone"],
                    role="student",
                    school=request.school,
                    branch=eff_branch,
                    is_verified=True,
                )
                sp = StudentProfile.objects.create(
                    id=u.id,
                    user=u,
                    school=request.school,
                    branch=eff_branch,
                    student_id=generate_student_id(request.school),
                    class_name=item["class"],
                    section=item["section"],
                    class_ref=cls_ref,
                    roll_number=item["rollNumber"],
                )
                if email_val:
                    send_credentials_mail(email_val, item["name"], sp.student_id, email_val, raw_pass)
                created_count += 1

    log_audit(
        request,
        "users.bulk_imported",
        "User",
        "",
        {"role": role, "created": created_count, "errors": len(errors)},
    )
    return ok(
        data={
            "dryRun": False,
            "created": created_count,
            "totalRows": len(rows),
            "validCount": len(valid_rows),
            "errorCount": len(errors),
            "errors": errors,
            "rows": row_reports,
        },
        message=f"Imported {created_count} {role}(s).",
    )


# ── STUDENT CATEGORIES, DOCUMENTS, PROMOTION & TRANSFER ──────────────────
class StudentCategoryListCreateView(APIView):
    permission_classes = [is_role("schooladmin")]

    def get(self, request):
        cats = StudentCategory.objects.filter(school=request.school).order_by("name")
        return ok(data=[{"_id": str(c.id), "id": str(c.id), "name": c.name, "description": c.description} for c in cats])

    def post(self, request):
        name = (request.data.get("name") or "").strip()
        if not name:
            return fail("Category name required.", 400)
        c, _ = StudentCategory.objects.get_or_create(
            school=request.school, name=name, defaults={"description": request.data.get("description") or ""}
        )
        return ok(data={"_id": str(c.id), "name": c.name, "description": c.description}, status_code=201)


@api_view(["DELETE"])
@permission_classes([is_role("schooladmin")])
def delete_student_category(request, pk):
    StudentCategory.objects.filter(id=pk, school=request.school).delete()
    return ok(message="Category deleted.")


class StudentDocumentListCreateView(APIView):
    parser_classes = [MultiPartParser, FormParser]

    def get_permissions(self):
        if self.request.method == "GET":
            return [IsAuthenticated()]
        return [is_role("schooladmin", "teacher")()]

    def get(self, request, student_id):
        if request.user.role == "student" and str(request.user.id) != str(student_id):
            return fail("Access denied.", 403)
        docs = StudentDocument.objects.filter(school=request.school, student__user_id=student_id).order_by("-created_at")
        return ok(
            data=[
                {
                    "_id": str(d.id),
                    "id": str(d.id),
                    "title": d.title,
                    "docType": d.doc_type,
                    "fileUrl": d.file_url,
                    "createdAt": d.created_at.isoformat() if d.created_at else None,
                }
                for d in docs
            ]
        )

    def post(self, request, student_id):
        sp = StudentProfile.objects.filter(user_id=student_id, school=request.school).first()
        if not sp:
            return fail("Student not found.", 404)
        f = request.FILES.get("file")
        title = (request.data.get("title") or "").strip()
        if not f or not title:
            return fail("title and file are required.", 400)
        allowed_storage, storage_msg = check_storage_limit(request.school, int(f.size or 0))
        if not allowed_storage:
            return fail(storage_msg, 403)
        doc = StudentDocument.objects.create(
            school=request.school,
            student=sp,
            title=title,
            doc_type=request.data.get("docType") or "other",
            file=f,
        )
        doc.file_url = request.build_absolute_uri(doc.file.url)
        doc.save(update_fields=["file_url"])
        return ok(
            data={"_id": str(doc.id), "title": doc.title, "docType": doc.doc_type, "fileUrl": doc.file_url},
            message="Document uploaded.",
            status_code=201,
        )


@api_view(["DELETE"])
@permission_classes([is_role("schooladmin", "teacher")])
def delete_student_document(request, doc_id):
    doc = StudentDocument.objects.filter(id=doc_id, school=request.school).first()
    if not doc:
        return fail("Document not found.", 404)
    if doc.file:
        doc.file.delete(save=False)
    doc.delete()
    return ok(message="Document deleted.")


@api_view(["POST"])
@permission_classes([is_role("schooladmin")])
def promote_students(request):
    student_ids = request.data.get("studentIds") or []
    target_class = (request.data.get("targetClass") or "").strip()
    target_section = (request.data.get("targetSection") or "").strip().upper()
    graduate = bool(request.data.get("graduate", False))

    if not student_ids:
        return fail("studentIds[] required.", 400)

    cls_ref = (
        SchoolClass.objects.filter(school=request.school, name=target_class, section=target_section).first()
        if target_class and not graduate
        else None
    )
    updated = 0
    with transaction.atomic():
        for sp in StudentProfile.objects.filter(school=request.school, user_id__in=student_ids):
            StudentTransfer.objects.create(
                school=request.school,
                student=sp,
                from_class=sp.class_name,
                from_section=sp.section,
                to_class="Alumni" if graduate else target_class,
                to_section="" if graduate else target_section,
                reason="Session Promotion",
                transferred_by=request.user,
            )
            if graduate:
                sp.status = "graduated"
                sp.user.is_active = False
                sp.user.save(update_fields=["is_active"])
            else:
                sp.class_name = target_class
                sp.section = target_section
                sp.class_ref = cls_ref
            sp.save()
            updated += 1

    log_audit(request, "students.promoted", "StudentProfile", "", {"count": updated, "graduate": graduate})
    return ok(data={"promoted": updated}, message=f"Processed {updated} student(s).")


@api_view(["POST"])
@permission_classes([is_role("schooladmin")])
def transfer_student(request, pk):
    sp = StudentProfile.objects.filter(user_id=pk, school=request.school).first()
    if not sp:
        return fail("Student not found.", 404)
    to_class = (request.data.get("toClass") or sp.class_name).strip()
    to_section = (request.data.get("toSection") or "").strip().upper()
    reason = request.data.get("reason") or "Transfer"
    mark_transferred = bool(request.data.get("externalTransfer", False))

    with transaction.atomic():
        StudentTransfer.objects.create(
            school=request.school,
            student=sp,
            from_class=sp.class_name,
            from_section=sp.section,
            to_class=to_class,
            to_section=to_section,
            reason=reason,
            transferred_by=request.user,
        )
        if mark_transferred:
            sp.status = "transferred"
            sp.user.is_active = False
            sp.user.save(update_fields=["is_active"])
        else:
            sp.class_name = to_class
            sp.section = to_section
            sp.class_ref = SchoolClass.objects.filter(school=request.school, name=to_class, section=to_section).first()
        sp.save()
    return ok(message="Student transfer recorded.")


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def list_student_transfers(request, student_id):
    if request.user.role == "student" and str(request.user.id) != str(student_id):
        return fail("Access denied.", 403)
    items = (
        StudentTransfer.objects.filter(school=request.school, student__user_id=student_id)
        .select_related("transferred_by")
        .order_by("-created_at")
    )
    return ok(
        data=[
            {
                "_id": str(t.id),
                "fromClass": t.from_class,
                "fromSection": t.from_section,
                "toClass": t.to_class,
                "toSection": t.to_section,
                "reason": t.reason,
                "transferredBy": t.transferred_by.name if t.transferred_by else "",
                "createdAt": t.created_at.isoformat() if t.created_at else None,
            }
            for t in items
        ]
    )


# ── PARENTS CRUD ─────────────────────────────────────────────────────────
@api_view(["GET"])
@permission_classes([is_role("schooladmin", "teacher")])
def list_parents(request):
    parents = ParentProfile.objects.filter(school=request.school).select_related("user").prefetch_related("students__user")
    return ok(data=[serialize_parent(p, populate_students=True) for p in parents])
