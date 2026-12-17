from django.db import models
from .models_enterprise import Branch, TenantAPIKey  # noqa: F401
from core.models import BaseModel


class SubscriptionPlan(BaseModel):
    name = models.CharField(max_length=100)
    code = models.CharField(max_length=40, unique=True)
    price_monthly = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    price_yearly = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    max_students = models.PositiveIntegerField(default=500)
    max_staff = models.PositiveIntegerField(default=50)
    max_storage_mb = models.PositiveIntegerField(default=1024)
    included_modules = models.JSONField(default=list, blank=True)
    is_active = models.BooleanField(default=True)


class TenantSubscription(BaseModel):
    STATUS_CHOICES = [
        ("trial", "trial"),
        ("active", "active"),
        ("past_due", "past_due"),
        ("cancelled", "cancelled"),
    ]
    school = models.OneToOneField("accounts.School", on_delete=models.CASCADE, related_name="subscription")
    plan = models.ForeignKey(SubscriptionPlan, on_delete=models.PROTECT, related_name="subscriptions")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="active")
    starts_at = models.DateField()
    ends_at = models.DateField(null=True, blank=True)


class SchoolTemplate(BaseModel):
    name = models.CharField(max_length=150, unique=True)
    description = models.TextField(blank=True, default="")
    default_classes = models.JSONField(default=list, blank=True)  # [{"name":"9","section":"A"}]
    default_subjects = models.JSONField(default=list, blank=True)  # [{"name":"Mathematics","code":"MATH"}]
    default_periods = models.JSONField(default=list, blank=True)  # [{"label":"Period 1","startTime":"08:00","endTime":"08:45","isBreak":false}]
    default_grading = models.CharField(max_length=32, default="percentage")
    is_active = models.BooleanField(default=True)


class TenantCustomization(BaseModel):
    school = models.ForeignKey("accounts.School", on_delete=models.CASCADE, related_name="customizations")
    key = models.CharField(max_length=100)
    config = models.JSONField(default=dict, blank=True)
    approved_by = models.ForeignKey(
        "accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="approved_customizations"
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["school", "key"], name="uniq_tenant_customization_key")
        ]


class PlatformAnnouncement(BaseModel):
    title = models.CharField(max_length=255)
    content = models.TextField()
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(
        "accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="platform_announcements"
    )

    class Meta:
        ordering = ["-created_at"]


class SupportTicket(BaseModel):
    PRIORITY_CHOICES = [("low", "low"), ("medium", "medium"), ("high", "high")]
    STATUS_CHOICES = [
        ("open", "open"),
        ("in_progress", "in_progress"),
        ("resolved", "resolved"),
        ("closed", "closed"),
    ]
    school = models.ForeignKey("accounts.School", on_delete=models.CASCADE, related_name="support_tickets")
    created_by = models.ForeignKey(
        "accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="support_tickets"
    )
    subject = models.CharField(max_length=255)
    message = models.TextField()
    priority = models.CharField(max_length=20, choices=PRIORITY_CHOICES, default="medium")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="open")
    admin_reply = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-created_at"]
