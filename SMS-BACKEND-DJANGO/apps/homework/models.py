from django.db import models
from core.models import BaseModel, SchoolScopedModel


class Homework(SchoolScopedModel):
    title = models.CharField(max_length=255)
    description = models.TextField()
    subject = models.CharField(max_length=150)
    class_name = models.CharField(max_length=100)
    section = models.CharField(max_length=20, blank=True, default="")
    due_date = models.DateTimeField()
    assigned_by = models.ForeignKey(
        "accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="assigned_homeworks"
    )
    attachments = models.JSONField(default=list, blank=True)
    max_marks = models.IntegerField(null=True, blank=True)
    is_active = models.BooleanField(default=True)


class HomeworkSubmission(BaseModel):
    STATUS_CHOICES = [
        ("submitted", "submitted"),
        ("late", "late"),
        ("graded", "graded"),
    ]
    homework = models.ForeignKey(Homework, on_delete=models.CASCADE, related_name="submissions")
    student = models.ForeignKey("accounts.StudentProfile", on_delete=models.CASCADE, related_name="homework_submissions")
    submitted_at = models.DateTimeField(auto_now_add=True)
    note = models.TextField(blank=True, default="")
    file = models.FileField(upload_to="homework-submissions/", null=True, blank=True)
    file_url = models.CharField(max_length=500, blank=True, default="")
    file_name = models.CharField(max_length=255, blank=True, default="")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="submitted")
    marks = models.FloatField(null=True, blank=True)
    feedback = models.TextField(blank=True, default="")

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["homework", "student"], name="uniq_homework_submission")
        ]
