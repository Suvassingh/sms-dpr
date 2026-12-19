from datetime import date
from django.db import transaction
from django.db.models import Count, Q
from rest_framework.views import APIView
from apps.accounts.models import (
    ParentProfile,
    SchoolClass,
    StudentProfile,
    TeacherPermission,
    TeacherProfile,
    User,
)
from apps.accounts.serializers import (
    serialize_admin,
    serialize_class,
    serialize_parent,
    serialize_student,
    serialize_teacher,
)
from core.mail import send_credentials_mail
from core.branch_access import can_access_record_branch, filter_queryset_by_branch, is_user_branch_restricted, resolve_branch_for_write
from core.permissions import is_role
from core.limits import check_staff_limit, check_student_limit
from core.responses import fail, ok
from core.sequences import generate_password, generate_student_id, generate_teacher_id


def _parse_date(val):
    if not val:
        return None
    if isinstance(val, date):
        return val
    try:
        return date.fromisoformat(str(val)[:10])
    except ValueError:
        return None


class AdminProfileView(APIView):
    permission_classes = [is_role("schooladmin")]

    def get(self, request):
        return ok(data=serialize_admin(request.user))

    def put(self, request):
        user = request.user
        school = user.school
        if "subdomain" in request.data or "customDomain" in request.data:
            from apps.platform.services import validate_and_normalize_domains

            has_sub = "subdomain" in request.data
            has_cd = "customDomain" in request.data
            clean_sub, clean_cd, err = validate_and_normalize_domains(
                school=school,
                subdomain_raw=request.data.get("subdomain") if has_sub else school.subdomain,
                custom_domain_raw=request.data.get("customDomain") if has_cd else school.custom_domain,
                check_sub=has_sub,
                check_cd=has_cd,
            )
            if err:
                return fail(err, 400)
            if has_sub:
                school.subdomain = clean_sub
            if has_cd:
                school.custom_domain = clean_cd
        for body_key, model_field in [
            ("schoolName", "school_name"),
            ("schoolAddress", "school_address"),
            ("schoolPhone", "school_phone"),
            ("schoolEmail", "school_email"),
            ("website", "website"),
            ("logo", "logo"),
        ]:
            if body_key in request.data and request.data[body_key] is not None:
                setattr(school, model_field, request.data[body_key])
        school.save()

        for body_key, model_field in [("name", "name"), ("phone", "phone")]:
            if body_key in request.data and request.data[body_key] is not None:
                setattr(user, model_field, request.data[body_key])
        user.save()
        return ok(data=serialize_admin(user), message="Profile updated.")


class AdminStatsView(APIView):
    permission_classes = [is_role("schooladmin")]

    def get(self, request):
        school = request.school
        total_teachers = TeacherProfile.objects.filter(school=school).count()
        active_teachers = TeacherProfile.objects.filter(school=school, user__is_active=True).count()
        total_students = StudentProfile.objects.filter(school=school).count()
        active_students = StudentProfile.objects.filter(school=school, user__is_active=True).count()
        return ok(
            data={
                "totalTeachers": total_teachers,
                "activeTeachers": active_teachers,
                "totalStudents": total_students,
                "activeStudents": active_students,
            }
        )


class AdminTeacherListCreateView(APIView):
    permission_classes = [is_role("schooladmin")]

    def get(self, request):
        qs = (
            TeacherProfile.objects.filter(school=request.school)
            .select_related("user", "school", "branch", "permissions")
            .prefetch_related("assigned_classes")
            .order_by("-created_at")
        )
        qs = filter_queryset_by_branch(qs, request, "branch_id")
        is_active = request.query_params.get("isActive")
        if is_active is not None:
            qs = qs.filter(user__is_active=(is_active.lower() == "true"))
        search = (request.query_params.get("search") or "").strip()
        if search:
            qs = qs.filter(
                Q(user__name__icontains=search)
                | Q(user__email__icontains=search)
                | Q(teacher_id__icontains=search)
            )
        data = [serialize_teacher(t, populate_school=False, populate_classes=True) for t in qs]
        return ok(data=data, count=len(data))

    def post(self, request):
        name = (request.data.get("name") or "").strip()
        email = (request.data.get("email") or "").strip().lower()
        if not name or not email:
            return fail("Name and email required.", 400)
        if User.objects.filter(email=email, role="teacher").exists():
            return fail("Teacher email already exists.", 400)
        allowed, msg = check_staff_limit(request.school, 1)
        if not allowed:
            return fail(msg, 403)

        try:
            branch = resolve_branch_for_write(
                request,
                request.data.get("branchId"),
                explicit_key_present=("branchId" in request.data),
            )
        except ValueError as exc:
            return fail(str(exc), 400)

        class_ids = request.data.get("classIds")
        cls_docs = []
        class_labels = request.data.get("classes") or []
        if isinstance(class_ids, list) and len(class_ids) > 0:
            cls_docs = list(SchoolClass.objects.filter(id__in=class_ids, school=request.school))
            class_labels = [f"{c.name}-{c.section}" for c in cls_docs]

        raw_password = generate_password()
        with transaction.atomic():
            user = User.objects.create_user(
                email=email,
                password=raw_password,
                name=name,
                phone=request.data.get("phone") or "",
                role="teacher",
                school=request.school,
                branch=branch,
                is_verified=True,
            )
            teacher = TeacherProfile.objects.create(
                id=user.id,
                user=user,
                school=request.school,
                branch=branch,
                teacher_id=generate_teacher_id(request.school),
                subjects=request.data.get("subjects") or [],
                classes=class_labels,
                qualification=request.data.get("qualification") or "",
                experience=request.data.get("experience") or "",
                designation=request.data.get("designation") or "Teacher",
            )
            TeacherPermission.objects.create(teacher=teacher, school=request.school)
            if cls_docs:
                teacher.assigned_classes.set(cls_docs)

        send_credentials_mail(email, name, teacher.teacher_id, email, raw_password)
        return ok(
            data=serialize_teacher(teacher, populate_school=False, populate_classes=False),
            message="Teacher created. Credentials sent to email.",
            status_code=201,
            tempPassword=raw_password,
        )


class AdminTeacherDetailView(APIView):
    permission_classes = [is_role("schooladmin")]

    def _get_teacher(self, request, pk):
        return (
            TeacherProfile.objects.select_related("user", "school", "branch", "permissions")
            .prefetch_related("assigned_classes")
            .filter(user_id=pk, school=request.school)
            .first()
        )

    def get(self, request, pk):
        teacher = self._get_teacher(request, pk)
        if not teacher:
            return fail("Teacher not found.", 404)
        if not can_access_record_branch(request, teacher.branch_id or teacher.user.branch_id):
            return fail("Access denied: Teacher belongs to another branch.", 403)
        return ok(data=serialize_teacher(teacher, populate_school=False, populate_classes=False))

    def put(self, request, pk):
        teacher = self._get_teacher(request, pk)
        if not teacher:
            return fail("Teacher not found.", 404)
        if not can_access_record_branch(request, teacher.branch_id or teacher.user.branch_id):
            return fail("Access denied: Teacher belongs to another branch.", 403)

        user = teacher.user
        if "branchId" in request.data:
            try:
                branch = resolve_branch_for_write(request, request.data.get("branchId"), explicit_key_present=True)
            except ValueError as exc:
                return fail(str(exc), 400)
            teacher.branch = branch
            user.branch = branch
        for body_key, field in [("name", "name"), ("phone", "phone"), ("isActive", "is_active")]:
            if body_key in request.data and request.data[body_key] is not None:
                setattr(user, field, request.data[body_key])
        user.save()

        for body_key, field in [
            ("subjects", "subjects"),
            ("qualification", "qualification"),
            ("experience", "experience"),
            ("designation", "designation"),
        ]:
            if body_key in request.data and request.data[body_key] is not None:
                setattr(teacher, field, request.data[body_key])

        class_ids = request.data.get("classIds")
        if isinstance(class_ids, list):
            if len(class_ids) == 0:
                teacher.assigned_classes.clear()
                teacher.classes = []
            else:
                cls_docs = list(SchoolClass.objects.filter(id__in=class_ids, school=request.school))
                teacher.assigned_classes.set(cls_docs)
                teacher.classes = [f"{c.name}-{c.section}" for c in cls_docs]
        elif request.data.get("classes") is not None:
            teacher.classes = request.data["classes"]

        teacher.save()
        teacher = self._get_teacher(request, pk)
        return ok(data=serialize_teacher(teacher, populate_school=False, populate_classes=True), message="Teacher updated.")

    def delete(self, request, pk):
        teacher = self._get_teacher(request, pk)
        if not teacher:
            return fail("Teacher not found.", 404)
        if not can_access_record_branch(request, teacher.branch_id or teacher.user.branch_id):
            return fail("Access denied: Teacher belongs to another branch.", 403)
        teacher.user.delete()
        return ok(message="Teacher deleted.")


class AdminTeacherPermissionsView(APIView):
    permission_classes = [is_role("schooladmin")]

    def put(self, request, pk):
        teacher = (
            TeacherProfile.objects.select_related("user", "school", "permissions")
            .prefetch_related("assigned_classes")
            .filter(user_id=pk, school=request.school)
            .first()
        )
        if not teacher:
            return fail("Teacher not found.", 404)

        perms_data = request.data.get("permissions") or {}
        if not isinstance(perms_data, dict):
            return fail("permissions must be an object.", 400)
        perms_obj, _ = TeacherPermission.objects.get_or_create(teacher=teacher, defaults={"school": request.school})
        perms_obj.set_from_dict(perms_data)
        perms_obj.assigned_by = request.user
        perms_obj.save()
        return ok(data=serialize_teacher(teacher, populate_school=False, populate_classes=False), message="Permissions updated.")


class AdminTeacherAssignClassView(APIView):
    permission_classes = [is_role("schooladmin")]

    def put(self, request, pk):
        teacher = (
            TeacherProfile.objects.select_related("user", "school", "permissions")
            .prefetch_related("assigned_classes")
            .filter(user_id=pk, school=request.school)
            .first()
        )
        if not teacher:
            return fail("Teacher not found.", 404)

        class_ids = request.data.get("classIds")
        if not isinstance(class_ids, list) or len(class_ids) == 0:
            teacher.assigned_classes.clear()
            teacher.classes = []
            teacher.save(update_fields=["classes"])
            return ok(data=serialize_teacher(teacher, populate_school=False, populate_classes=False), message="Classes unassigned.")

        cls_docs = list(SchoolClass.objects.filter(id__in=class_ids, school=request.school))
        teacher.assigned_classes.set(cls_docs)
        teacher.classes = [f"{c.name}-{c.section}" for c in cls_docs]
        teacher.save(update_fields=["classes"])
        teacher = (
            TeacherProfile.objects.select_related("user", "school", "permissions")
            .prefetch_related("assigned_classes")
            .get(pk=teacher.pk)
        )
        return ok(data=serialize_teacher(teacher, populate_school=False, populate_classes=True), message="Classes assigned.")


class AdminStudentListCreateView(APIView):
    def get_permissions(self):
        if self.request.method == "GET":
            return [is_role("schooladmin", "accountant", "receptionist", "teacher")()]
        return [is_role("schooladmin", "receptionist")()]

    def get(self, request):
        qs = (
            StudentProfile.objects.filter(school=request.school)
            .select_related("user", "school", "branch", "class_teacher__user", "parent__user")
            .order_by("class_name", "roll_number")
        )
        qs = filter_queryset_by_branch(qs, request, "branch_id")
        is_active = request.query_params.get("isActive")
        if is_active is not None:
            qs = qs.filter(user__is_active=(is_active.lower() == "true"))
        student_class = request.query_params.get("studentClass")
        if student_class:
            qs = qs.filter(class_name=student_class)
        section = request.query_params.get("section")
        if section:
            qs = qs.filter(section=section)
        search = (request.query_params.get("search") or "").strip()
        if search:
            qs = qs.filter(
                Q(user__name__icontains=search)
                | Q(student_id__icontains=search)
                | Q(roll_number__icontains=search)
            )

        from apps.attendance.models import AttendanceRecord
        from apps.fees.models import FeePayment, FeeStructure

        students = list(qs)
        fee_map = {}
        for p in FeePayment.objects.filter(school=request.school).values("student_id", "status"):
            fee_map.setdefault(str(p["student_id"]), []).append(p["status"])

        classes_with_fees = set(
            FeeStructure.objects.filter(school=request.school, is_active=True).values_list("class_name", flat=True)
        )

        att_map = {}
        for rec in AttendanceRecord.objects.filter(school=request.school).values("student_id", "status"):
            sid = str(rec["student_id"])
            entry = att_map.setdefault(sid, {"present": 0, "total": 0})
            entry["total"] += 1
            if rec["status"] in ("present", "late"):
                entry["present"] += 1

        data = []
        for s in students:
            sid = str(s.id)
            statuses = fee_map.get(sid, [])
            if not statuses:
                fee_status = "pending" if s.class_name in classes_with_fees else "clear"
            elif any(st in ("pending", "overdue") for st in statuses):
                fee_status = "pending"
            elif any(st == "partial" for st in statuses):
                fee_status = "partial"
            else:
                fee_status = "paid"

            att = att_map.get(sid)
            attendance_pct = round((att["present"] / att["total"]) * 100) if att and att["total"] > 0 else 0
            data.append(
                serialize_student(
                    s,
                    populate_school=False,
                    populate_relations=True,
                    extra={"feeStatus": fee_status, "attendance": attendance_pct},
                )
            )
        return ok(data=data, count=len(data))

    def post(self, request):
        name = (request.data.get("name") or "").strip()
        student_class = (request.data.get("studentClass") or "").strip()
        if not name or not student_class:
            return fail("Name and class required.", 400)
        allowed, msg = check_student_limit(request.school, 1)
        if not allowed:
            return fail(msg, 403)

        email = (request.data.get("email") or "").strip().lower() or None
        section = (request.data.get("section") or "").strip()
        class_teacher_id = request.data.get("classTeacher") or None
        class_teacher = None
        if class_teacher_id:
            class_teacher = TeacherProfile.objects.filter(user_id=class_teacher_id, school=request.school).first()

        class_ref = SchoolClass.objects.filter(
            school=request.school, name=student_class, section=section.upper()
        ).first()

        try:
            if "branchId" in request.data:
                branch = resolve_branch_for_write(request, request.data.get("branchId"), explicit_key_present=True)
            elif is_user_branch_restricted(request):
                branch = resolve_branch_for_write(request, None)
            else:
                branch = class_ref.branch if (class_ref and class_ref.branch_id) else None
        except ValueError as exc:
            return fail(str(exc), 400)

        if class_ref and class_ref.branch_id and branch and str(class_ref.branch_id) != str(branch.id):
            if is_user_branch_restricted(request):
                return fail("Access denied: Selected class belongs to another branch.", 403)

        raw_password = generate_password()
        parent_profile = None
        parent_raw_pass = None
        parent_email = (request.data.get("parentEmail") or "").strip().lower()
        parent_name = (request.data.get("parentName") or "").strip()

        with transaction.atomic():
            user = User.objects.create_user(
                email=email,
                password=raw_password,
                name=name,
                phone=request.data.get("phone") or "",
                role="student",
                school=request.school,
                branch=branch,
                is_verified=True,
            )
            student = StudentProfile.objects.create(
                id=user.id,
                user=user,
                school=request.school,
                branch=branch,
                student_id=generate_student_id(request.school),
                class_name=student_class,
                section=section,
                class_ref=class_ref,
                roll_number=request.data.get("rollNumber") or "",
                date_of_birth=_parse_date(request.data.get("dateOfBirth")),
                gender=request.data.get("gender") or "male",
                address=request.data.get("address") or "",
                blood_group=request.data.get("bloodGroup") or "",
                class_teacher=class_teacher,
                category_id=request.data.get("categoryId") or None,
            )

            if parent_name and parent_email:
                existing_parent_user = User.objects.filter(email=parent_email, role="parent").first()
                if existing_parent_user and hasattr(existing_parent_user, "parent_profile"):
                    parent_profile = existing_parent_user.parent_profile
                else:
                    parent_raw_pass = generate_password()
                    pu = User.objects.create_user(
                        email=parent_email,
                        password=parent_raw_pass,
                        name=parent_name,
                        phone=request.data.get("parentPhone") or "",
                        role="parent",
                        school=request.school,
                        is_verified=True,
                    )
                    parent_profile = ParentProfile.objects.create(
                        id=pu.id,
                        user=pu,
                        school=request.school,
                        relation=request.data.get("parentRelation") or "father",
                    )
                student.parent = parent_profile
                student.save(update_fields=["parent"])

        if parent_profile and parent_raw_pass:
            send_credentials_mail(parent_email, parent_name, "PARENT", parent_email, parent_raw_pass)
        if email:
            send_credentials_mail(email, name, student.student_id, email, raw_password)

        return ok(
            data=serialize_student(student, populate_school=False, populate_relations=False),
            message="Student created successfully.",
            status_code=201,
            tempPassword=raw_password,
            parent=serialize_parent(parent_profile, populate_students=False) if parent_profile else None,
        )


class AdminStudentDetailView(APIView):
    def get_permissions(self):
        if self.request.method == "GET":
            return [is_role("schooladmin", "accountant", "receptionist", "teacher")()]
        return [is_role("schooladmin", "receptionist")()]

    def _get_student(self, request, pk):
        return (
            StudentProfile.objects.select_related("user", "school", "branch", "class_teacher__user", "parent__user", "category")
            .filter(user_id=pk, school=request.school)
            .first()
        )

    def get(self, request, pk):
        student = self._get_student(request, pk)
        if not student:
            return fail("Student not found.", 404)
        if not can_access_record_branch(request, student.branch_id or student.user.branch_id):
            return fail("Access denied: Student belongs to another branch.", 403)
        return ok(data=serialize_student(student, populate_school=False, populate_relations=True))

    def put(self, request, pk):
        student = self._get_student(request, pk)
        if not student:
            return fail("Student not found.", 404)
        if not can_access_record_branch(request, student.branch_id or student.user.branch_id):
            return fail("Access denied: Student belongs to another branch.", 403)

        user = student.user
        if "branchId" in request.data:
            try:
                branch = resolve_branch_for_write(request, request.data.get("branchId"), explicit_key_present=True)
            except ValueError as exc:
                return fail(str(exc), 400)
            student.branch = branch
            user.branch = branch
        for body_key, field in [
            ("name", "name"),
            ("phone", "phone"),
            ("isActive", "is_active"),
            ("photo", "photo"),
        ]:
            if body_key in request.data and request.data[body_key] is not None:
                setattr(user, field, request.data[body_key])
        user.save()

        for body_key, field in [
            ("class", "class_name"),
            ("section", "section"),
            ("rollNumber", "roll_number"),
            ("gender", "gender"),
            ("address", "address"),
            ("bloodGroup", "blood_group"),
        ]:
            if body_key in request.data and request.data[body_key] is not None:
                setattr(student, field, request.data[body_key])

        if "dateOfBirth" in request.data:
            student.date_of_birth = _parse_date(request.data["dateOfBirth"])
        if "classTeacher" in request.data:
            ct_id = request.data["classTeacher"]
            student.class_teacher = (
                TeacherProfile.objects.filter(user_id=ct_id, school=request.school).first() if ct_id else None
            )
        if "categoryId" in request.data:
            student.category_id = request.data["categoryId"] or None
        if "status" in request.data and request.data["status"]:
            student.status = request.data["status"]
        student.save()
        student = self._get_student(request, pk)
        return ok(data=serialize_student(student, populate_school=False, populate_relations=False), message="Student updated.")

    def delete(self, request, pk):
        student = self._get_student(request, pk)
        if not student:
            return fail("Student not found.", 404)
        if not can_access_record_branch(request, student.branch_id or student.user.branch_id):
            return fail("Access denied: Student belongs to another branch.", 403)
        student.user.delete()
        return ok(message="Student deleted.")


class AdminStudentAIPermissionView(APIView):
    permission_classes = [is_role("schooladmin")]

    def patch(self, request, pk):
        student = StudentProfile.objects.select_related("user").filter(user_id=pk, school=request.school).first()
        if not student:
            return fail("Student not found.", 404)
        can_use_ai = bool(request.data.get("canUseAI"))
        student.can_use_ai = can_use_ai
        student.save(update_fields=["can_use_ai"])
        msg = f"AI access {'granted' if can_use_ai else 'revoked'}."
        return ok(data=serialize_student(student, populate_school=False, populate_relations=False), message=msg)


class AdminClassListCreateView(APIView):
    def get_permissions(self):
        if self.request.method == "GET":
            return [is_role("schooladmin", "accountant", "receptionist", "teacher")()]
        return [is_role("schooladmin")()]

    def get(self, request):
        classes = (
            SchoolClass.objects.filter(school=request.school)
            .select_related("class_teacher__user", "branch")
            .order_by("name", "section")
        )
        classes = filter_queryset_by_branch(classes, request, "branch_id")
        # Aggregate active student counts per (class_name, section)
        stu_qs = StudentProfile.objects.filter(school=request.school, user__is_active=True)
        stu_qs = filter_queryset_by_branch(stu_qs, request, "branch_id")
        counts_qs = (
            stu_qs.values("class_name", "section")
            .annotate(total=Count("id"))
        )
        count_map = {(row["class_name"], (row["section"] or "").upper()): row["total"] for row in counts_qs}
        data = [
            serialize_class(c, include_student_count=True, student_count=count_map.get((c.name, c.section.upper()), 0))
            for c in classes
        ]
        return ok(data=data, count=len(data))

    def post(self, request):
        name = (request.data.get("name") or "").strip()
        section = (request.data.get("section") or "").strip().upper()
        if not name or not section:
            return fail("Class name and section required.", 400)
        if SchoolClass.objects.filter(school=request.school, name=name, section=section).exists():
            return fail("Class already exists.", 400)

        try:
            branch = resolve_branch_for_write(
                request,
                request.data.get("branchId"),
                explicit_key_present=("branchId" in request.data),
            )
        except ValueError as exc:
            return fail(str(exc), 400)

        ct_id = request.data.get("classTeacher") or None
        class_teacher = TeacherProfile.objects.filter(user_id=ct_id, school=request.school).first() if ct_id else None
        cls = SchoolClass.objects.create(
            school=request.school,
            branch=branch,
            name=name,
            section=section,
            class_teacher=class_teacher,
            room=request.data.get("room") or "",
            subjects=request.data.get("subjects") or [],
        )
        return ok(data=serialize_class(cls), message="Class created.", status_code=201)


class AdminClassDetailView(APIView):
    permission_classes = [is_role("schooladmin")]

    def put(self, request, pk):
        cls = SchoolClass.objects.select_related("class_teacher__user", "branch").filter(id=pk, school=request.school).first()
        if not cls:
            return fail("Class not found.", 404)
        if not can_access_record_branch(request, cls.branch_id):
            return fail("Access denied: Class belongs to another branch.", 403)
        if "branchId" in request.data:
            try:
                cls.branch = resolve_branch_for_write(request, request.data.get("branchId"), explicit_key_present=True)
            except ValueError as exc:
                return fail(str(exc), 400)
        for body_key, field in [("name", "name"), ("section", "section"), ("room", "room"), ("subjects", "subjects")]:
            if body_key in request.data and request.data[body_key] is not None:
                setattr(cls, field, request.data[body_key])
        if "classTeacher" in request.data:
            ct_id = request.data["classTeacher"]
            cls.class_teacher = (
                TeacherProfile.objects.filter(user_id=ct_id, school=request.school).first() if ct_id else None
            )
        cls.save()
        cls = SchoolClass.objects.select_related("class_teacher__user", "branch").get(pk=cls.pk)
        return ok(data=serialize_class(cls), message="Class updated.")

    def delete(self, request, pk):
        cls = SchoolClass.objects.filter(id=pk, school=request.school).first()
        if not cls:
            return fail("Class not found.", 404)
        if not can_access_record_branch(request, cls.branch_id):
            return fail("Access denied: Class belongs to another branch.", 403)
        cls.delete()
        return ok(message="Class deleted.")
