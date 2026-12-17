from django.db import models
from core.models import SchoolScopedModel


class Subject(SchoolScopedModel):
    name = models.CharField(max_length=150)
    code = models.CharField(max_length=40)
    description = models.TextField(blank=True, default="")
    classes = models.ManyToManyField(
        "accounts.SchoolClass",
        blank=True,
        related_name="assigned_subjects",
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["school", "code"], name="uniq_subject_school_code")
        ]

    def save(self, *args, **kwargs):
        self.name = (self.name or "").strip()
        self.code = (self.code or "").strip().upper()
        self.description = (self.description or "").strip()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.name} ({self.code})"


class SchoolPeriod(SchoolScopedModel):
    label = models.CharField(max_length=100)
    start_time = models.CharField(max_length=20)
    end_time = models.CharField(max_length=20)
    is_break = models.BooleanField(default=False)
    period_number = models.IntegerField(null=True, blank=True)
    order = models.IntegerField()

    class Meta:
        indexes = [models.Index(fields=["school", "order"])]
        ordering = ["order"]

    def __str__(self):
        return f"{self.label} ({self.start_time}-{self.end_time})"


class TimetableEntry(SchoolScopedModel):
    DAY_CHOICES = [
        ("Monday", "Monday"),
        ("Tuesday", "Tuesday"),
        ("Wednesday", "Wednesday"),
        ("Thursday", "Thursday"),
        ("Friday", "Friday"),
        ("Saturday", "Saturday"),
    ]
    class_ref = models.ForeignKey(
        "accounts.SchoolClass",
        on_delete=models.CASCADE,
        related_name="timetable_entries",
    )
    teacher = models.ForeignKey(
        "accounts.TeacherProfile",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="timetable_entries",
    )
    day = models.CharField(max_length=20, choices=DAY_CHOICES)
    period_number = models.PositiveIntegerField()
    subject = models.CharField(max_length=150)
    start_time = models.CharField(max_length=20, blank=True, default="")
    end_time = models.CharField(max_length=20, blank=True, default="")

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["school", "class_ref", "day", "period_number"],
                name="uniq_timetable_slot",
            )
        ]
        ordering = ["day", "period_number"]


class Classroom(SchoolScopedModel):
    room_number = models.CharField(max_length=50)
    building = models.CharField(max_length=100, blank=True, default="")
    capacity = models.PositiveIntegerField(default=40)
    room_type = models.CharField(max_length=50, default="classroom")  # classroom, lab, hall

    class Meta:
        constraints = [models.UniqueConstraint(fields=["school", "room_number"], name="uniq_school_classroom")]


class LessonPlan(SchoolScopedModel):
    STATUS_CHOICES = [("draft", "draft"), ("in_progress", "in_progress"), ("completed", "completed")]
    teacher = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL)
    class_ref = models.ForeignKey("accounts.SchoolClass", null=True, blank=True, on_delete=models.SET_NULL)
    subject = models.CharField(max_length=150)
    title = models.CharField(max_length=255)
    topic = models.CharField(max_length=255, blank=True, default="")
    content = models.TextField(blank=True, default="")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="draft")


class Syllabus(SchoolScopedModel):
    class_ref = models.ForeignKey("accounts.SchoolClass", null=True, blank=True, on_delete=models.SET_NULL)
    subject = models.CharField(max_length=150)
    title = models.CharField(max_length=255)
    topics = models.JSONField(default=list, blank=True)  # [{"title":"...", "completed": false}]
