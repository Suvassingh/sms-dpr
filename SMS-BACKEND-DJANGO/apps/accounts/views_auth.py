from datetime import timedelta
from django.db import transaction
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from apps.accounts.models import School, SchoolSettings, StudentProfile, User
from apps.accounts.serializers import (
    serialize_admin,
    serialize_any_user,
    serialize_parent,
    serialize_student,
    serialize_teacher,
)
from core.authentication import generate_token
from core.mail import send_otp_mail, send_password_reset_mail
from core.responses import fail, ok
from core.sequences import generate_otp, generate_school_code


@api_view(["POST"])
@permission_classes([AllowAny])
def school_signup(request):
    school_name = (request.data.get("schoolName") or "").strip()
    name = (request.data.get("name") or "").strip()
    email = (request.data.get("email") or "").strip().lower()
    password = request.data.get("password") or ""
    if not school_name or not name or not email or not password:
        return fail("School name, admin name, email, password required.", 400)

    if User.objects.filter(email=email, role="schooladmin").exists():
        return fail("Email already registered.", 400)

    from apps.platform.models import SchoolTemplate
    from apps.platform.services import provision_school_from_template, validate_and_normalize_domains

    sub_raw = request.data.get("subdomain")
    clean_sub = None
    if sub_raw is not None and str(sub_raw).strip():
        clean_sub, _, dom_err = validate_and_normalize_domains(None, subdomain_raw=sub_raw, check_sub=True)
        if dom_err:
            return fail(dom_err, 400)

    tpl = None
    tpl_id = request.data.get("templateId")
    if tpl_id:
        tpl = SchoolTemplate.objects.filter(id=tpl_id, is_active=True).first()
        if not tpl:
            return fail("Selected school template not found.", 400)

    otp = generate_otp()
    with transaction.atomic():
        school = School.objects.create(
            school_name=school_name,
            school_code=generate_school_code(),
            school_email=email,
            school_address=request.data.get("schoolAddress") or "",
            school_phone=request.data.get("schoolPhone") or "",
            subdomain=clean_sub,
            status="pending_review",
            is_verified=False,
            otp=otp,
            otp_expire=timezone.now() + timedelta(minutes=5),
        )
        SchoolSettings.objects.get_or_create(school=school)
        User.objects.create_user(
            id=school.id,
            email=email,
            password=password,
            name=name,
            phone=request.data.get("phone") or "",
            role="schooladmin",
            school=school,
            is_verified=False,
        )
        if tpl:
            provision_school_from_template(school, tpl)

    send_otp_mail(email, otp)
    return ok(
        message="OTP sent to email. Verify to complete signup.",
        status_code=201,
        email=email,
        subdomain=clean_sub,
        templateApplied=tpl.name if tpl else None,
    )


@api_view(["POST"])
@permission_classes([AllowAny])
def verify_signup_otp(request):
    email = (request.data.get("email") or "").strip().lower()
    otp = str(request.data.get("otp") or "").strip()

    user = User.objects.select_related("school").filter(email=email, role="schooladmin").first()
    if not user or not user.school:
        return fail("Admin not found.", 404)
    school = user.school
    if school.is_verified:
        return fail("Already verified.", 400)
    if school.otp != otp or not school.otp_expire or school.otp_expire < timezone.now():
        return fail("Invalid or expired OTP.", 400)

    school.is_verified = True
    school.otp = None
    school.otp_expire = None
    school.save(update_fields=["is_verified", "otp", "otp_expire"])
    user.is_verified = True
    user.save(update_fields=["is_verified"])

    if school.status == "pending_review":
        return ok(
            message="Email verified! Your school registration request has been submitted for Platform Admin approval.",
            pendingApproval=True,
            schoolStatus=school.status,
            email=user.email,
        )

    token = generate_token(user)
    return ok(
        message="School registered successfully!",
        token=token,
        user={
            "_id": str(user.id),
            "id": str(user.id),
            "name": user.name,
            "email": user.email,
            "role": "schooladmin",
            "schoolName": school.school_name,
            "schoolCode": school.school_code,
        },
    )


@api_view(["POST"])
@permission_classes([AllowAny])
def resend_otp(request):
    email = (request.data.get("email") or "").strip().lower()
    user = User.objects.select_related("school").filter(email=email, role="schooladmin").first()
    if not user or not user.school:
        return fail("Admin not found.", 404)
    school = user.school
    if school.is_verified:
        return fail("Already verified.", 400)

    otp = generate_otp()
    school.otp = otp
    school.otp_expire = timezone.now() + timedelta(minutes=5)
    school.save(update_fields=["otp", "otp_expire"])
    send_otp_mail(email, otp)
    return ok(message="OTP resent.")


@api_view(["POST"])
@permission_classes([AllowAny])
def platform_login(request):
    email = (request.data.get("email") or "").strip().lower()
    password = request.data.get("password") or ""

    user = User.objects.filter(email=email, role="platformadmin").first()
    if not user:
        return fail("No platform admin found with this email.", 404)
    if not user.check_password(password):
        return fail("Incorrect password.", 401)
    if not user.is_active:
        return fail("Account deactivated.", 403)

    token = generate_token(user)
    return ok(
        message="Login successful",
        token=token,
        user={
            "_id": str(user.id),
            "id": str(user.id),
            "name": user.name,
            "email": user.email,
            "role": "platformadmin",
        },
    )


@api_view(["POST"])
@permission_classes([AllowAny])
def admin_login(request):
    email = (request.data.get("email") or "").strip().lower()
    password = request.data.get("password") or ""

    user = User.objects.select_related("school").filter(email=email, role="schooladmin").first()
    if not user:
        pa = User.objects.filter(email=email, role="platformadmin").first()
        if pa:
            if not pa.check_password(password):
                return fail("Incorrect password.", 401)
            if not pa.is_active:
                return fail("Account deactivated.", 403)
            return ok(
                message="Login successful",
                token=generate_token(pa),
                user={"_id": str(pa.id), "id": str(pa.id), "name": pa.name, "email": pa.email, "role": "platformadmin"},
            )
        return fail("No school found with this email.", 404)
    if not user.check_password(password):
        return fail("Incorrect password.", 401)
    if not user.school or not user.school.is_verified:
        return fail("Email not verified.", 401)
    if not user.is_active:
        return fail("Account deactivated.", 403)
    if user.school and user.school.status == "pending_review":
        return fail("Your school registration is pending approval by Platform Admin.", 403)
    if user.school and user.school.status in ("suspended", "deactivated"):
        return fail("School subscription suspended or deactivated.", 403)

    token = generate_token(user)
    return ok(message="Login successful", token=token, user=serialize_admin(user))


@api_view(["POST"])
@permission_classes([AllowAny])
def teacher_login(request):
    email = (request.data.get("email") or "").strip().lower()
    password = request.data.get("password") or ""

    user = (
        User.objects.select_related("school", "teacher_profile", "teacher_profile__permissions")
        .filter(email=email, role="teacher")
        .first()
    )
    if not user or not hasattr(user, "teacher_profile"):
        return fail("No teacher account found with this email.", 404)
    if not user.check_password(password):
        return fail("Incorrect password.", 401)
    if not user.is_active:
        return fail("Account deactivated.", 403)
    if user.school and user.school.status == "pending_review":
        return fail("Your school registration is pending approval by Platform Admin.", 403)
    if user.school and user.school.status in ("suspended", "deactivated"):
        return fail("School subscription suspended or deactivated.", 403)

    token = generate_token(user)
    return ok(
        message="Login successful",
        token=token,
        user=serialize_teacher(user.teacher_profile, populate_school=True),
    )


@api_view(["POST"])
@permission_classes([AllowAny])
def student_login(request):
    student_id = (request.data.get("studentId") or "").strip()
    password = request.data.get("password") or ""

    profile = (
        StudentProfile.objects.select_related("user", "school", "class_teacher__user", "parent__user")
        .filter(student_id=student_id)
        .first()
    )
    if not profile:
        return fail("No student found with this Student ID.", 404)
    user = profile.user
    if not user.has_usable_password():
        return fail("Password not set. Contact admin.", 400)
    if not user.check_password(password):
        return fail("Incorrect password.", 401)
    if not user.is_active:
        return fail("Account deactivated.", 403)
    if user.school and user.school.status == "pending_review":
        return fail("Your school registration is pending approval by Platform Admin.", 403)
    if user.school and user.school.status in ("suspended", "deactivated"):
        return fail("School subscription suspended or deactivated.", 403)

    token = generate_token(user)
    return ok(
        message="Login successful",
        token=token,
        user=serialize_student(profile, populate_school=True),
    )


@api_view(["POST"])
@permission_classes([AllowAny])
def parent_login(request):
    email = (request.data.get("email") or "").strip().lower()
    password = request.data.get("password") or ""

    user = (
        User.objects.select_related("school", "parent_profile")
        .filter(email=email, role="parent")
        .first()
    )
    if not user or not hasattr(user, "parent_profile"):
        return fail("No parent account found with this email.", 404)
    if not user.check_password(password):
        return fail("Incorrect password.", 401)
    if not user.is_active:
        return fail("Account deactivated.", 403)
    if user.school and user.school.status == "pending_review":
        return fail("Your school registration is pending approval by Platform Admin.", 403)
    if user.school and user.school.status in ("suspended", "deactivated"):
        return fail("School subscription suspended or deactivated.", 403)

    token = generate_token(user)
    return ok(
        message="Login successful",
        token=token,
        user=serialize_parent(user.parent_profile, populate_students=True),
    )


@api_view(["POST"])
@permission_classes([AllowAny])
def forgot_password(request):
    email = (request.data.get("email") or "").strip().lower()
    role = (request.data.get("role") or "").strip().lower()
    if not email:
        return fail("Email is required.", 400)

    valid_roles = ("schooladmin", "teacher", "parent", "student", "accountant", "receptionist", "librarian", "platformadmin")
    qs = User.objects.filter(email=email)
    if role:
        if role not in valid_roles:
            return fail("User not found.", 404)
        qs = qs.filter(role=role)

    users = list(qs)
    if not users:
        return fail("User not found.", 404)

    otp = generate_otp()
    exp = timezone.now() + timedelta(minutes=10)
    for u in users:
        u.reset_otp = otp
        u.reset_otp_expire = exp
        u.save(update_fields=["reset_otp", "reset_otp_expire"])
    send_password_reset_mail(email, otp)
    return ok(message="Password reset OTP sent to email.")


@api_view(["POST"])
@permission_classes([AllowAny])
def reset_password(request):
    email = (request.data.get("email") or "").strip().lower()
    otp = str(request.data.get("otp") or request.data.get("token") or "").strip()
    new_password = request.data.get("newPassword") or ""
    role = (request.data.get("role") or "").strip().lower()
    if not email or not otp or len(new_password) < 6:
        return fail("Email, OTP/token, and newPassword (min 6 chars) are required.", 400)

    valid_roles = ("schooladmin", "teacher", "parent", "student", "accountant", "receptionist", "librarian", "platformadmin")
    qs = User.objects.filter(email=email)
    if role:
        if role not in valid_roles:
            return fail("User not found.", 404)
        qs = qs.filter(role=role)

    users = list(qs)
    if not users:
        return fail("User not found.", 404)

    now = timezone.now()
    matched = [u for u in users if u.reset_otp == otp and u.reset_otp_expire and u.reset_otp_expire >= now]
    if not matched:
        return fail("Invalid or expired OTP.", 400)

    for u in matched:
        u.set_password(new_password)
        u.reset_otp = None
        u.reset_otp_expire = None
        u.save(update_fields=["password", "reset_otp", "reset_otp_expire"])
    return ok(message="Password reset successful. Please login.")


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def change_password(request):
    old_password = request.data.get("oldPassword") or ""
    new_password = request.data.get("newPassword") or ""
    user = request.user
    if not user.check_password(old_password):
        return fail("Old password incorrect.", 400)
    user.set_password(new_password)
    user.save(update_fields=["password"])
    return ok(message="Password changed successfully.")


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def get_profile(request):
    return ok(user=serialize_any_user(request.user))


def _staff_role_login(request, role_name: str):
    email = (request.data.get("email") or "").strip().lower()
    password = request.data.get("password") or ""
    user = User.objects.select_related("school").filter(email=email, role=role_name).first()
    if not user or not user.check_password(password):
        return fail("Invalid email or password.", 401)
    if not user.is_active:
        return fail("Account is deactivated.", 403)
    if user.school and user.school.status == "pending_review":
        return fail("Your school registration is pending approval by Platform Admin.", 403)
    if user.school and user.school.status in ("suspended", "deactivated"):
        return fail("School subscription suspended or deactivated.", 403)
    token = generate_token(user)
    return ok(token=token, user=serialize_any_user(user))


@api_view(["POST"])
@permission_classes([AllowAny])
def accountant_login(request):
    return _staff_role_login(request, "accountant")


@api_view(["POST"])
@permission_classes([AllowAny])
def receptionist_login(request):
    return _staff_role_login(request, "receptionist")
