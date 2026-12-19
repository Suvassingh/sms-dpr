from rest_framework import serializers
from apps.accounts.models import (
    ParentProfile,
    School,
    SchoolClass,
    StudentProfile,
    TeacherPermission,
    TeacherProfile,
    User,
)


def _branch_fields(obj) -> dict:
    bid = getattr(obj, "branch_id", None)
    b = getattr(obj, "branch", None) if bid else None
    return {
        "branchId": str(bid) if bid else None,
        "branchName": b.name if b else "",
    }


def serialize_school_summary(school: School):
    if not school:
        return None
    return {
        "_id": str(school.id),
        "id": str(school.id),
        "schoolName": school.school_name,
        "schoolCode": school.school_code,
    }


def serialize_admin(user: User) -> dict:
    school = user.school
    return {
        "_id": str(user.id),
        "id": str(user.id),
        "name": user.name,
        "email": user.email,
        "phone": user.phone,
        "role": "schooladmin",
        "isActive": user.is_active,
        "isVerified": school.is_verified if school else user.is_verified,
        "schoolName": school.school_name if school else "",
        "schoolCode": school.school_code if school else "",
        "schoolAddress": school.school_address if school else "",
        "schoolPhone": school.school_phone if school else "",
        "schoolEmail": school.school_email if school else "",
        "website": school.website if school else "",
        "subdomain": school.subdomain if school else None,
        "customDomain": school.custom_domain if school else None,
        "logo": school.logo if school else "",
        **_branch_fields(user),
        "isBranchRestricted": bool(getattr(user, "branch_id", None)),
        "createdAt": user.created_at.isoformat() if user.created_at else None,
        "updatedAt": user.updated_at.isoformat() if user.updated_at else None,
    }


def serialize_class(cls: SchoolClass, include_student_count: bool = False, student_count: int = 0) -> dict:
    ct = None
    if cls.class_teacher_id and cls.class_teacher:
        ct = {
            "_id": str(cls.class_teacher.user_id),
            "id": str(cls.class_teacher.user_id),
            "name": cls.class_teacher.user.name,
            "teacherId": cls.class_teacher.teacher_id,
        }
    data = {
        "_id": str(cls.id),
        "id": str(cls.id),
        "name": cls.name,
        "section": cls.section,
        "classTeacher": ct,
        "school": str(cls.school_id),
        "room": cls.room,
        "subjects": cls.subjects or [],
        **_branch_fields(cls),
        "createdAt": cls.created_at.isoformat() if cls.created_at else None,
        "updatedAt": cls.updated_at.isoformat() if cls.updated_at else None,
    }
    if include_student_count:
        data["studentCount"] = student_count
    return data


def serialize_teacher(profile: TeacherProfile, populate_school: bool = False, populate_classes: bool = True) -> dict:
    user = profile.user
    perms_obj = getattr(profile, "permissions", None)
    perms = perms_obj.to_dict() if perms_obj else TeacherPermission().to_dict()

    if populate_classes:
        assigned = [
            {
                "_id": str(c.id),
                "id": str(c.id),
                "name": c.name,
                "section": c.section,
                "room": c.room,
            }
            for c in profile.assigned_classes.all()
        ]
    else:
        assigned = [str(cid) for cid in profile.assigned_classes.values_list("id", flat=True)]

    return {
        "_id": str(user.id),
        "id": str(user.id),
        "name": user.name,
        "email": user.email,
        "phone": user.phone,
        "teacherId": profile.teacher_id,
        "school": serialize_school_summary(profile.school) if populate_school else str(profile.school_id),
        "subjects": profile.subjects or [],
        "classes": profile.classes or [],
        "assignedClasses": assigned,
        "qualification": profile.qualification,
        "experience": profile.experience,
        "designation": profile.designation,
        "role": "teacher",
        "permissions": perms,
        "isActive": user.is_active,
        "isVerified": user.is_verified,
        "badges": profile.badges or [],
        "points": profile.points,
        **(_branch_fields(profile) if getattr(profile, "branch_id", None) else _branch_fields(user)),
        "isBranchRestricted": bool(getattr(user, "branch_id", None)),
        "createdAt": user.created_at.isoformat() if user.created_at else None,
        "updatedAt": user.updated_at.isoformat() if user.updated_at else None,
    }


def serialize_student(
    profile: StudentProfile,
    populate_school: bool = False,
    populate_relations: bool = True,
    extra: dict | None = None,
) -> dict:
    user = profile.user
    ct = None
    if profile.class_teacher_id and profile.class_teacher:
        if populate_relations:
            ct = {
                "_id": str(profile.class_teacher.user_id),
                "id": str(profile.class_teacher.user_id),
                "name": profile.class_teacher.user.name,
                "teacherId": profile.class_teacher.teacher_id,
                "email": profile.class_teacher.user.email,
            }
        else:
            ct = str(profile.class_teacher.user_id)

    parent = None
    if profile.parent_id and profile.parent:
        if populate_relations:
            parent = {
                "_id": str(profile.parent.user_id),
                "id": str(profile.parent.user_id),
                "name": profile.parent.user.name,
                "email": profile.parent.user.email,
                "phone": profile.parent.user.phone,
                "relation": profile.parent.relation,
            }
        else:
            parent = str(profile.parent.user_id)

    data = {
        "_id": str(user.id),
        "id": str(user.id),
        "name": user.name,
        "email": user.email,
        "phone": user.phone,
        "photo": user.photo,
        "studentId": profile.student_id,
        "profileId": str(profile.id),
        "status": profile.status,
        "categoryId": str(profile.category_id) if profile.category_id else None,
        "categoryName": profile.category.name if (profile.category_id and profile.category) else "",
        "school": serialize_school_summary(profile.school) if populate_school else str(profile.school_id),
        "class": profile.class_name,
        "section": profile.section,
        "rollNumber": profile.roll_number,
        "dateOfBirth": profile.date_of_birth.isoformat() if profile.date_of_birth else None,
        "gender": profile.gender,
        "address": profile.address,
        "bloodGroup": profile.blood_group,
        "classTeacher": ct,
        "parent": parent,
        "role": "student",
        "isActive": user.is_active,
        "isVerified": user.is_verified,
        "canUseAI": profile.can_use_ai,
        "badges": profile.badges or [],
        "points": profile.points,
        "streakDays": profile.streak_days,
        "lastAttendance": profile.last_attendance.isoformat() if profile.last_attendance else None,
        "moodHistory": profile.mood_history or [],
        **(_branch_fields(profile) if getattr(profile, "branch_id", None) else _branch_fields(user)),
        "createdAt": user.created_at.isoformat() if user.created_at else None,
        "updatedAt": user.updated_at.isoformat() if user.updated_at else None,
    }
    if extra:
        data.update(extra)
    return data


def serialize_parent(profile: ParentProfile, populate_students: bool = True) -> dict:
    user = profile.user
    if populate_students:
        students = [
            {
                "_id": str(s.user_id),
                "id": str(s.user_id),
                "name": s.user.name,
                "studentId": s.student_id,
                "class": s.class_name,
                "section": s.section,
            }
            for s in profile.students.select_related("user").all()
        ]
    else:
        students = [str(uid) for uid in profile.students.values_list("user_id", flat=True)]

    return {
        "_id": str(user.id),
        "id": str(user.id),
        "name": user.name,
        "email": user.email,
        "phone": user.phone,
        "alternatePhone": profile.alternate_phone,
        "address": profile.address,
        "occupation": profile.occupation,
        "relation": profile.relation,
        "school": str(profile.school_id),
        "students": students,
        "role": "parent",
        "isActive": user.is_active,
        **_branch_fields(user),
        "createdAt": user.created_at.isoformat() if user.created_at else None,
        "updatedAt": user.updated_at.isoformat() if user.updated_at else None,
    }


def serialize_any_user(user: User) -> dict:
    if user.role == "schooladmin":
        return serialize_admin(user)
    if user.role == "teacher" and hasattr(user, "teacher_profile"):
        return serialize_teacher(user.teacher_profile, populate_school=True)
    if user.role == "student" and hasattr(user, "student_profile"):
        return serialize_student(user.student_profile, populate_school=True)
    if user.role == "parent" and hasattr(user, "parent_profile"):
        return serialize_parent(user.parent_profile, populate_students=True)
    return {
        "_id": str(user.id),
        "id": str(user.id),
        "name": user.name,
        "email": user.email,
        "role": user.role,
        **_branch_fields(user),
        "isBranchRestricted": bool(getattr(user, "branch_id", None)),
    }


class SchoolSignupSerializer(serializers.Serializer):
    schoolName = serializers.CharField(max_length=255)
    schoolAddress = serializers.CharField(required=False, allow_blank=True, default="")
    schoolPhone = serializers.CharField(required=False, allow_blank=True, default="")
    name = serializers.CharField(max_length=255)
    email = serializers.EmailField()
    password = serializers.CharField(min_length=6)
    phone = serializers.CharField(required=False, allow_blank=True, default="")
