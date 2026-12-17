from django.db import models
from core.models import SchoolScopedModel


class Exam(SchoolScopedModel):
    TYPE_CHOICES = [
        ("unit-test", "unit-test"),
        ("mid-term", "mid-term"),
        ("final", "final"),
        ("practical", "practical"),
        ("assignment", "assignment"),
    ]
    STATUS_CHOICES = [
        ("upcoming", "upcoming"),
        ("ongoing", "ongoing"),
        ("completed", "completed"),
        ("cancelled", "cancelled"),
    ]
    title = models.CharField(max_length=255)
    class_name = models.CharField(max_length=100)
    section = models.CharField(max_length=20, blank=True, default="")
    subject = models.CharField(max_length=150)
    date = models.DateField()
    start_time = models.CharField(max_length=20, blank=True, default="")
    end_time = models.CharField(max_length=20, blank=True, default="")
    total_marks = models.IntegerField()
    passing_marks = models.IntegerField()
    exam_type = models.CharField(max_length=30, choices=TYPE_CHOICES, default="unit-test")
    created_by = models.ForeignKey(
        "accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="created_exams"
    )
    instructions = models.TextField(blank=True, default="")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="upcoming")


class Test(SchoolScopedModel):
    STATUS_CHOICES = [
        ("upcoming", "upcoming"),
        ("completed", "completed"),
        ("cancelled", "cancelled"),
    ]
    title = models.CharField(max_length=255)
    class_ref = models.ForeignKey("accounts.SchoolClass", on_delete=models.CASCADE, related_name="tests")
    subject = models.ForeignKey("academics.Subject", on_delete=models.CASCADE, related_name="tests")
    date = models.DateField()
    total_marks = models.PositiveIntegerField()
    duration = models.PositiveIntegerField()  # minutes
    description = models.TextField(blank=True, default="")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="upcoming")


class ScheduledExam(SchoolScopedModel):
    TYPE_CHOICES = [
        ("midterm", "midterm"),
        ("final", "final"),
        ("unit", "unit"),
        ("annual", "annual"),
    ]
    STATUS_CHOICES = [
        ("upcoming", "upcoming"),
        ("ongoing", "ongoing"),
        ("completed", "completed"),
    ]
    title = models.CharField(max_length=255)
    class_ref = models.ForeignKey("accounts.SchoolClass", on_delete=models.CASCADE, related_name="scheduled_exams")
    exam_type = models.CharField(max_length=20, choices=TYPE_CHOICES)
    start_date = models.DateField()
    end_date = models.DateField()
    description = models.TextField(blank=True, default="")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="upcoming")


class ExamSubject(SchoolScopedModel):
    exam = models.ForeignKey(ScheduledExam, on_delete=models.CASCADE, related_name="exam_subjects")
    subject = models.ForeignKey("academics.Subject", on_delete=models.CASCADE, related_name="exam_subjects")
    date = models.DateField()
    total_marks = models.PositiveIntegerField()
    duration = models.PositiveIntegerField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["exam", "subject"], name="uniq_exam_subject")
        ]


class Result(SchoolScopedModel):
    SOURCE_CHOICES = [
        ("exam", "exam"),
        ("test", "test"),
        ("scheduledExam", "scheduledExam"),
    ]
    source_type = models.CharField(max_length=20, choices=SOURCE_CHOICES, default="exam")
    exam = models.ForeignKey(Exam, null=True, blank=True, on_delete=models.CASCADE, related_name="results")
    test = models.ForeignKey(Test, null=True, blank=True, on_delete=models.CASCADE, related_name="results")
    scheduled_exam = models.ForeignKey(
        ScheduledExam, null=True, blank=True, on_delete=models.CASCADE, related_name="results"
    )
    exam_subject = models.ForeignKey(
        ExamSubject, null=True, blank=True, on_delete=models.CASCADE, related_name="results"
    )
    student = models.ForeignKey("accounts.StudentProfile", on_delete=models.CASCADE, related_name="results")
    marks_obtained = models.FloatField()
    total_marks = models.FloatField()
    grade = models.CharField(max_length=10, blank=True, default="")
    percentage = models.IntegerField(default=0)
    is_passed = models.BooleanField(default=False)
    remarks = models.TextField(blank=True, default="")
    entered_by = models.ForeignKey(
        "accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="entered_results"
    )
    is_published = models.BooleanField(default=False)
    published_at = models.DateTimeField(null=True, blank=True)

    def save(self, *args, **kwargs):
        if self.total_marks:
            pct = round((self.marks_obtained / self.total_marks) * 100)
        else:
            pct = 0
        self.percentage = pct
        self.is_passed = self.marks_obtained >= (self.total_marks * 0.33)
        if pct >= 90:
            self.grade = "A+"
        elif pct >= 80:
            self.grade = "A"
        elif pct >= 70:
            self.grade = "B+"
        elif pct >= 60:
            self.grade = "B"
        elif pct >= 50:
            self.grade = "C"
        elif pct >= 33:
            self.grade = "D"
        else:
            self.grade = "F"
        super().save(*args, **kwargs)


class ExamTypeConfig(SchoolScopedModel):
    name = models.CharField(max_length=100)
    code = models.CharField(max_length=40)
    weightage = models.PositiveIntegerField(default=100)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["school", "code"], name="uniq_school_exam_type")]


class GradingScale(SchoolScopedModel):
    name = models.CharField(max_length=100)
    is_default = models.BooleanField(default=False)
    bands = models.JSONField(default=list, blank=True)  # [{"minPct":90,"maxPct":100,"grade":"A+","isPass":true}]
