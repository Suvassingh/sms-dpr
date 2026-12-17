from django.db import models
from django.utils import timezone

from core.models import SchoolScopedModel


class VisitorLog(SchoolScopedModel):
    visitor_name = models.CharField(max_length=150)
    phone = models.CharField(max_length=30, blank=True, default="")
    purpose = models.CharField(max_length=255)
    person_to_meet = models.CharField(max_length=150, blank=True, default="")
    id_card_no = models.CharField(max_length=80, blank=True, default="")
    pass_number = models.CharField(max_length=50, blank=True, default="")
    check_in = models.DateTimeField(default=timezone.now)
    check_out = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-check_in"]

    def __str__(self):
        return f"{self.visitor_name} ({self.purpose})"


class AdmissionEnquiry(SchoolScopedModel):
    STATUS_CHOICES = [
        ("new", "New"),
        ("follow_up", "Follow-up"),
        ("converted", "Converted"),
        ("closed", "Closed"),
    ]
    student_name = models.CharField(max_length=150)
    parent_name = models.CharField(max_length=150, blank=True, default="")
    phone = models.CharField(max_length=30)
    email = models.EmailField(blank=True, default="")
    target_grade = models.CharField(max_length=60, blank=True, default="")
    source = models.CharField(max_length=80, blank=True, default="walk-in")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="new")
    next_follow_up = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True, default="")
    converted_student_id = models.UUIDField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.student_name} ({self.status})"
