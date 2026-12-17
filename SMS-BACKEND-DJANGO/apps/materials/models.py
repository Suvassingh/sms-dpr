from django.db import models
from core.models import SchoolScopedModel


class StudyMaterial(SchoolScopedModel):
    TYPE_CHOICES = [
        ("pdf", "pdf"),
        ("notes", "notes"),
        ("paper", "paper"),
        ("worksheet", "worksheet"),
    ]
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True, default="")
    subject = models.CharField(max_length=150)
    class_name = models.CharField(max_length=100)
    section = models.CharField(max_length=20, blank=True, default="")
    type = models.CharField(max_length=20, choices=TYPE_CHOICES, default="pdf")
    file = models.FileField(upload_to="study-materials/", blank=True, null=True)
    file_url = models.CharField(max_length=500, blank=True, default="")
    file_public_id = models.CharField(max_length=255, blank=True, default="")
    file_name = models.CharField(max_length=255, blank=True, default="")
    uploaded_by = models.ForeignKey(
        "accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="study_materials"
    )
    uploader_name = models.CharField(max_length=255, blank=True, default="")
    downloads = models.PositiveIntegerField(default=0)
