import uuid
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models
from django.db.models import Q
from core.models import BaseModel, SchoolScopedModel


PERMISSION_KEYS = [
    "canCreateStudent",
    "canEditStudent",
    "canDeleteStudent",
    "canViewAllStudents",
    "canMarkAttendance",
    "canViewAttendance",
    "canManageFees",
    "canViewFees",
    "canCreateExam",
    "canEnterMarks",
    "canViewExams",
    "canPostNotice",
    "canViewNotices",
    "canAssignHomework",
    "canViewHomework",
    "canPostNoticeBoard",
    "canManageLibrary",
    "canDailyChallenge",
    "canAwardBadges",
]

PERMISSION_KEY_TO_FIELD = {
    "canCreateStudent": "can_create_student",
    "canEditStudent": "can_edit_student",
    "canDeleteStudent": "can_delete_student",
    "canViewAllStudents": "can_view_all_students",
    "canMarkAttendance": "can_mark_attendance",
    "canViewAttendance": "can_view_attendance",
    "canManageFees": "can_manage_fees",
    "canViewFees": "can_view_fees",
    "canCreateExam": "can_create_exam",
    "canEnterMarks": "can_enter_marks",
    "canViewExams": "can_view_exams",
    "canPostNotice": "can_post_notice",
    "canViewNotices": "can_view_notices",
    "canAssignHomework": "can_assign_homework",
    "canViewHomework": "can_view_homework",
    "canPostNoticeBoard": "can_post_notice_board",
    "canManageLibrary": "can_manage_library",
    "canDailyChallenge": "can_daily_challenge",
    "canAwardBadges": "can_award_badges",
}


class School(BaseModel):
    STATUS_CHOICES = [
        ("pending_review", "pending_review"),
        ("active", "active"),
        ("suspended", "suspended"),
        ("deactivated", "deactivated"),
    ]
    school_name = models.CharField(max_length=255)
    school_code = models.CharField(max_length=40, unique=True)
    school_address = models.TextField(blank=True, default="")
    school_phone = models.CharField(max_length=50, blank=True, default="")
    school_email = models.EmailField(blank=True, default="")
    website = models.CharField(max_length=255, blank=True, default="")
    logo = models.CharField(max_length=500, blank=True, default="")
    logo_file = models.ImageField(upload_to="school-logos/", null=True, blank=True)
    primary_color = models.CharField(max_length=20, default="#F97316")
    secondary_color = models.CharField(max_length=20, default="#EA580C")
    subdomain = models.CharField(max_length=100, unique=True, null=True, blank=True)
    custom_domain = models.CharField(max_length=255, unique=True, null=True, blank=True)
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default="active")
    is_verified = models.BooleanField(default=False)
    otp = models.CharField(max_length=16, null=True, blank=True)
    otp_expire = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.school_name} ({self.school_code})"


class UserManager(BaseUserManager):
    def create_user(self, email=None, password=None, **extra_fields):
        if email:
            email = self.normalize_email(email).lower()
        role = extra_fields.setdefault("role", "student")
        uid = extra_fields.get("id") or uuid.uuid4()
        extra_fields["id"] = uid
        extra_fields.setdefault("username", f"{role}:{uid}")
        user = self.model(email=email, **extra_fields)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save(using=self._db)
        return user

    def create_superuser(self, username, email=None, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("role", "schooladmin")
        extra_fields.setdefault("name", username)
        extra_fields["username"] = username
        return self.create_user(email=email, password=password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin, BaseModel):
    ROLE_CHOICES = [
        ("platformadmin", "Platform Admin"),
        ("schooladmin", "School Admin"),
        ("teacher", "Teacher"),
        ("accountant", "Accountant"),
        ("receptionist", "Receptionist"),
        ("librarian", "Librarian"),
        ("student", "Student"),
        ("parent", "Parent"),
    ]

    username = models.CharField(max_length=150, unique=True)
    name = models.CharField(max_length=255)
    email = models.EmailField(null=True, blank=True)
    phone = models.CharField(max_length=50, blank=True, default="")
    photo = models.CharField(max_length=500, blank=True, default="")
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default="student")
    school = models.ForeignKey(
        School,
        on_delete=models.CASCADE,
        related_name="users",
        null=True,
        blank=True,
    )
    branch = models.ForeignKey(
        "platform.Branch",
        on_delete=models.SET_NULL,
        related_name="users",
        null=True,
        blank=True,
    )
    is_active = models.BooleanField(default=True)
    is_verified = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    reset_otp = models.CharField(max_length=16, null=True, blank=True)
    reset_otp_expire = models.DateTimeField(null=True, blank=True)

    objects = UserManager()

    USERNAME_FIELD = "username"
    REQUIRED_FIELDS = []

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["email", "role"],
                condition=Q(email__isnull=False) & ~Q(email=""),
                name="uniq_user_email_role",
            )
        ]

    def save(self, *args, **kwargs):
        if not self.username:
            self.username = f"{self.role}:{self.id}"
        if self.email:
            self.email = self.email.lower()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.name} ({self.role})"


class SchoolCounter(BaseModel):
    school = models.ForeignKey(School, on_delete=models.CASCADE, related_name="counters")
    key = models.CharField(max_length=64)
    value = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["school", "key"], name="uniq_school_counter_key")
        ]


class SchoolClass(SchoolScopedModel):
    branch = models.ForeignKey(
        "platform.Branch",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="classes",
    )
    name = models.CharField(max_length=100)
    section = models.CharField(max_length=20)
    class_teacher = models.ForeignKey(
        "TeacherProfile",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="homeroom_classes",
    )
    room = models.CharField(max_length=50, blank=True, default="")
    subjects = models.JSONField(default=list, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["school", "name", "section"],
                name="uniq_school_class_section",
            )
        ]

    def save(self, *args, **kwargs):
        self.section = (self.section or "").strip().upper()
        self.name = (self.name or "").strip()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.name}-{self.section}"


class TeacherProfile(SchoolScopedModel):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="teacher_profile")
    branch = models.ForeignKey(
        "platform.Branch",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="teachers",
    )
    teacher_id = models.CharField(max_length=40, unique=True)
    subjects = models.JSONField(default=list, blank=True)
    classes = models.JSONField(default=list, blank=True)
    assigned_classes = models.ManyToManyField(SchoolClass, blank=True, related_name="teachers")
    qualification = models.CharField(max_length=255, blank=True, default="")
    experience = models.CharField(max_length=100, blank=True, default="")
    designation = models.CharField(max_length=100, blank=True, default="Teacher")
    badges = models.JSONField(default=list, blank=True)
    points = models.IntegerField(default=0)

    def __str__(self):
        return f"{self.user.name} ({self.teacher_id})"


class TeacherPermission(SchoolScopedModel):
    teacher = models.OneToOneField(TeacherProfile, on_delete=models.CASCADE, related_name="permissions")
    assigned_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="assigned_permissions")

    can_create_student = models.BooleanField(default=False)
    can_edit_student = models.BooleanField(default=False)
    can_delete_student = models.BooleanField(default=False)
    can_view_all_students = models.BooleanField(default=False)
    can_mark_attendance = models.BooleanField(default=False)
    can_view_attendance = models.BooleanField(default=False)
    can_manage_fees = models.BooleanField(default=False)
    can_view_fees = models.BooleanField(default=False)
    can_create_exam = models.BooleanField(default=False)
    can_enter_marks = models.BooleanField(default=False)
    can_view_exams = models.BooleanField(default=True)
    can_post_notice = models.BooleanField(default=False)
    can_view_notices = models.BooleanField(default=True)
    can_assign_homework = models.BooleanField(default=False)
    can_view_homework = models.BooleanField(default=True)
    can_post_notice_board = models.BooleanField(default=False)
    can_manage_library = models.BooleanField(default=False)
    can_daily_challenge = models.BooleanField(default=False)
    can_award_badges = models.BooleanField(default=False)

    def to_dict(self) -> dict:
        return {k: getattr(self, f) for k, f in PERMISSION_KEY_TO_FIELD.items()}

    def to_key_list(self) -> list:
        return [k for k, f in PERMISSION_KEY_TO_FIELD.items() if getattr(self, f)]

    def set_from_dict(self, data: dict):
        for k, f in PERMISSION_KEY_TO_FIELD.items():
            if k in data:
                setattr(self, f, bool(data[k]))

    def set_from_key_list(self, keys: list):
        key_set = set(keys)
        for k, f in PERMISSION_KEY_TO_FIELD.items():
            setattr(self, f, k in key_set)


class ParentProfile(SchoolScopedModel):
    RELATION_CHOICES = [
        ("father", "father"),
        ("mother", "mother"),
        ("guardian", "guardian"),
    ]
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="parent_profile")
    alternate_phone = models.CharField(max_length=50, blank=True, default="")
    address = models.TextField(blank=True, default="")
    occupation = models.CharField(max_length=100, blank=True, default="")
    relation = models.CharField(max_length=20, choices=RELATION_CHOICES, default="father")

    def __str__(self):
        return self.user.name


class StudentProfile(SchoolScopedModel):
    GENDER_CHOICES = [
        ("male", "male"),
        ("female", "female"),
        ("other", "other"),
    ]
    STATUS_CHOICES = [
        ("active", "active"),
        ("inactive", "inactive"),
        ("graduated", "graduated"),
        ("transferred", "transferred"),
        ("withdrawn", "withdrawn"),
    ]
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="student_profile")
    branch = models.ForeignKey(
        "platform.Branch",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="students",
    )
    student_id = models.CharField(max_length=40, unique=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="active")
    category = models.ForeignKey(
        "accounts.StudentCategory", null=True, blank=True, on_delete=models.SET_NULL, related_name="students"
    )
    class_name = models.CharField(max_length=100, blank=True, default="")
    section = models.CharField(max_length=20, blank=True, default="")
    class_ref = models.ForeignKey(
        SchoolClass,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="students",
    )
    roll_number = models.CharField(max_length=40, blank=True, default="")
    date_of_birth = models.DateField(null=True, blank=True)
    gender = models.CharField(max_length=20, choices=GENDER_CHOICES, default="male")
    address = models.TextField(blank=True, default="")
    blood_group = models.CharField(max_length=10, blank=True, default="")
    class_teacher = models.ForeignKey(
        TeacherProfile,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="students",
    )
    parent = models.ForeignKey(
        ParentProfile,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="students",
    )
    can_use_ai = models.BooleanField(default=True)
    badges = models.JSONField(default=list, blank=True)
    points = models.IntegerField(default=0)
    streak_days = models.IntegerField(default=0)
    last_attendance = models.DateTimeField(null=True, blank=True)
    mood_history = models.JSONField(default=list, blank=True)

    def __str__(self):
        return f"{self.user.name} ({self.student_id})"


def default_enabled_modules():
    return {
        "attendance": True,
        "fees": True,
        "exams": True,
        "homework": True,
        "materials": True,
        "library": True,
        "transport": True,
        "timetable": True,
        "notices": True,
        "ai": True,
        "gamification": True,
        "chat": True,
        "hr": True,
        "frontoffice": True,
        "hostel": True,
        "inventory": True,
    }


def default_notification_prefs():
    return {
        "emailAlerts": True,
        "smsAlerts": False,
        "attendanceAlerts": True,
        "feeReminders": True,
        "examNotifications": True,
    }


class AcademicSession(SchoolScopedModel):
    name = models.CharField(max_length=40)
    start_date = models.DateField()
    end_date = models.DateField()
    is_current = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["school", "name"], name="uniq_school_academic_session")
        ]
        ordering = ["-start_date"]

    def __str__(self):
        return f"{self.name} ({'Current' if self.is_current else 'Inactive'})"


class SchoolSettings(BaseModel):
    school = models.OneToOneField(School, on_delete=models.CASCADE, related_name="settings")
    timezone = models.CharField(max_length=64, default="Asia/Kolkata")
    date_format = models.CharField(max_length=32, default="DD/MM/YYYY")
    currency_symbol = models.CharField(max_length=10, default="₹")
    language = models.CharField(max_length=20, default="en")
    grading_scale = models.CharField(max_length=32, default="percentage")
    term_structure = models.CharField(max_length=32, default="semester")
    attendance_lock_days = models.PositiveIntegerField(default=7)
    enabled_modules = models.JSONField(default=default_enabled_modules, blank=True)
    notification_prefs = models.JSONField(default=default_notification_prefs, blank=True)


class AuditLog(SchoolScopedModel):
    actor = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="audit_logs")
    actor_name = models.CharField(max_length=255, blank=True, default="")
    actor_role = models.CharField(max_length=30, blank=True, default="")
    action = models.CharField(max_length=80)
    entity_type = models.CharField(max_length=80)
    entity_id = models.CharField(max_length=80, blank=True, default="")
    changes = models.JSONField(default=dict, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]


class CustomRole(SchoolScopedModel):
    name = models.CharField(max_length=80)
    permissions = models.JSONField(default=list, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["school", "name"], name="uniq_school_custom_role")]


class UserInvitation(SchoolScopedModel):
    email = models.EmailField()
    name = models.CharField(max_length=255)
    role = models.CharField(max_length=30, default="teacher")
    branch = models.ForeignKey(
        "platform.Branch",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="invitations",
    )
    token = models.CharField(max_length=100, unique=True)
    expires_at = models.DateTimeField()
    accepted_at = models.DateTimeField(null=True, blank=True)


class StudentCategory(SchoolScopedModel):
    name = models.CharField(max_length=80)
    description = models.TextField(blank=True, default="")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["school", "name"], name="uniq_school_student_category")]


class StudentDocument(SchoolScopedModel):
    student = models.ForeignKey(StudentProfile, on_delete=models.CASCADE, related_name="documents")
    title = models.CharField(max_length=255)
    doc_type = models.CharField(max_length=50, default="other")
    file = models.FileField(upload_to="student-docs/")
    file_url = models.CharField(max_length=500, blank=True, default="")


class StudentTransfer(SchoolScopedModel):
    student = models.ForeignKey(StudentProfile, on_delete=models.CASCADE, related_name="transfers")
    from_class = models.CharField(max_length=100, blank=True, default="")
    from_section = models.CharField(max_length=20, blank=True, default="")
    to_class = models.CharField(max_length=100, blank=True, default="")
    to_section = models.CharField(max_length=20, blank=True, default="")
    reason = models.TextField(blank=True, default="")
    transferred_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)
