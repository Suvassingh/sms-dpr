from django.db import transaction
from django.db.models import Q
from rest_framework.decorators import api_view, permission_classes
from rest_framework.views import APIView
from apps.accounts.models import SchoolClass, StudentProfile, TeacherPermission, TeacherProfile, User
from apps.accounts.serializers import serialize_student, serialize_teacher
from core.limits import check_student_limit
from core.permissions import has_teacher_perm, is_role
from core.responses import fail, ok
from core.sequences import generate_password, generate_student_id


class TeacherMeView(APIView):
    permission_classes = [is_role("teacher")]

    def get(self, request):
        teacher = (
            TeacherProfile.objects.select_related("user", "school", "permissions")
            .prefetch_related("assigned_classes")
            .get(user=request.user)
        )
        return ok(data=serialize_teacher(teacher, populate_school=True, populate_classes=True))

    def put(self, request):
        teacher = request.user.teacher_profile
        user = request.user
        for body_key, field in [("name", "name"), ("phone", "phone")]:
            if body_key in request.data and request.data[body_key] is not None:
                setattr(user, field, request.data[body_key])
        user.save()
        for body_key, field in [("qualification", "qualification"), ("experience", "experience")]:
            if body_key in request.data and request.data[body_key] is not None:
                setattr(teacher, field, request.data[body_key])
        teacher.save()
        return ok(
            data=serialize_teacher(teacher, populate_school=False, populate_classes=False),
            message="Profile updated.",
        )


@api_view(["GET"])
@permission_classes([is_role("teacher")])
def get_my_students(request):
    teacher = request.user.teacher_profile
    assigned = list(teacher.assigned_classes.all())
    if not assigned:
        return ok(data=[], count=0, message="No class assigned")

    cond = Q()
    for c in assigned:
        cond |= Q(class_name=c.name, section=c.section)

    students = (
        StudentProfile.objects.filter(school=request.school, user__is_active=True)
        .filter(cond)
        .select_related("user", "school", "class_teacher__user", "parent__user")
        .order_by("class_name", "roll_number")
    )
    data = [serialize_student(s, populate_school=False, populate_relations=False) for s in students]
    return ok(data=data, count=len(data))


@api_view(["POST"])
@permission_classes([is_role("teacher"), has_teacher_perm("canCreateStudent")])
def create_student_by_teacher(request):
    name = (request.data.get("name") or "").strip()
    student_class = (request.data.get("studentClass") or "").strip()
    if not name or not student_class:
        return fail("Name and class required.", 400)
    allowed, msg = check_student_limit(request.school, 1)
    if not allowed:
        return fail(msg, 403)

    section = (request.data.get("section") or "").strip()
    class_ref = SchoolClass.objects.filter(
        school=request.school, name=student_class, section=section.upper()
    ).first()
    raw_pass = generate_password()
    with transaction.atomic():
        user = User.objects.create_user(
            email=None,
            password=raw_pass,
            name=name,
            phone=request.data.get("phone") or "",
            role="student",
            school=request.school,
            is_verified=True,
        )
        student = StudentProfile.objects.create(
            id=user.id,
            user=user,
            school=request.school,
            student_id=generate_student_id(request.school),
            class_name=student_class,
            section=section,
            class_ref=class_ref,
            roll_number=request.data.get("rollNumber") or "",
            class_teacher=request.user.teacher_profile,
        )
    return ok(
        data=serialize_student(student, populate_school=False, populate_relations=False),
        message="Student created.",
        status_code=201,
        tempPassword=raw_pass,
    )


@api_view(["GET"])
@permission_classes([is_role("teacher")])
def get_my_permissions(request):
    perms = getattr(request.user.teacher_profile, "permissions", None)
    data = perms.to_dict() if perms else TeacherPermission().to_dict()
    return ok(permissions=data)
