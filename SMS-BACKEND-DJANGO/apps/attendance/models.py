from django.db import models
from core.models import BaseModel, SchoolScopedModel


class AttendanceSession(SchoolScopedModel):
    class_name = models.CharField(max_length=100)
    section = models.CharField(max_length=20, blank=True, default="")
    date = models.DateField()
    marked_by = models.ForeignKey(
        "accounts.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="marked_attendance_sessions",
    )
    subject = models.CharField(max_length=150, blank=True, default="")

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["school", "class_name", "section", "date"],
                name="uniq_attendance_session",
            )
        ]


class AttendanceEntry(BaseModel):
    STATUS_CHOICES = [
        ("present", "present"),
        ("absent", "absent"),
        ("late", "late"),
        ("holiday", "holiday"),
        ("leave", "leave"),
    ]
    session = models.ForeignKey(AttendanceSession, on_delete=models.CASCADE, related_name="records")
    student = models.ForeignKey("accounts.StudentProfile", on_delete=models.CASCADE, related_name="attendance_entries")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="present")
    remark = models.TextField(blank=True, default="")


class AttendanceRecord(SchoolScopedModel):
    STATUS_CHOICES = [
        ("present", "present"),
        ("absent", "absent"),
        ("late", "late"),
    ]
    student = models.ForeignKey("accounts.StudentProfile", on_delete=models.CASCADE, related_name="attendance_records")
    class_ref = models.ForeignKey("accounts.SchoolClass", on_delete=models.CASCADE, related_name="attendance_records")
    date = models.DateField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES)
    marked_by_id = models.UUIDField()
    marked_by_role = models.CharField(max_length=20)
    marked_by_name = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["school", "student", "date"],
                name="uniq_attendance_record_student_date",
            )
        ]


class StaffAttendance(SchoolScopedModel):
    STATUS_CHOICES = [
        ("present", "present"),
        ("absent", "absent"),
        ("late", "late"),
        ("half_day", "half_day"),
        ("leave", "leave"),
    ]
    staff = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="staff_attendance")
    date = models.DateField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="present")
    remarks = models.TextField(blank=True, default="")
    marked_by = models.ForeignKey(
        "accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="marked_staff_attendance"
    )

    class Meta:
        constraints = [models.UniqueConstraint(fields=["school", "staff", "date"], name="uniq_staff_attendance_date")]


class StudentLeaveRequest(SchoolScopedModel):
    STATUS_CHOICES = [("pending", "Pending"), ("approved", "Approved"), ("rejected", "Rejected")]
    student = models.ForeignKey("accounts.StudentProfile", on_delete=models.CASCADE, related_name="leave_requests")
    parent = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="child_leave_requests")
    start_date = models.DateField()
    end_date = models.DateField()
    reason = models.TextField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")

    class Meta:
        ordering = ["-created_at"]
