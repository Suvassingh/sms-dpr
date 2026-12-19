import secrets
from django.db import models
from core.models import SchoolScopedModel


class Branch(SchoolScopedModel):
    name = models.CharField(max_length=150)
    code = models.CharField(max_length=40, blank=True, default="")
    address = models.TextField(blank=True, default="")
    phone = models.CharField(max_length=40, blank=True, default="")
    email = models.EmailField(blank=True, default="")
    principal_name = models.CharField(max_length=150, blank=True, default="")
    is_main = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    class Meta:
        unique_together = ("school", "name")
        ordering = ["-is_main", "name"]

    def __str__(self):
        return self.name


class TenantAPIKey(SchoolScopedModel):
    name = models.CharField(max_length=120)
    key_prefix = models.CharField(max_length=16, blank=True, default="")
    key_hash = models.CharField(max_length=128)
    scopes = models.JSONField(default=list, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    allowed_ips = models.CharField(max_length=500, blank=True, default="")
    created_by = models.ForeignKey(
        "accounts.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="created_api_keys",
    )
    request_count = models.PositiveIntegerField(default=0)
    branch = models.ForeignKey(
        Branch,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="api_keys",
    )
    is_active = models.BooleanField(default=True)
    last_used_at = models.DateTimeField(null=True, blank=True)

    @classmethod
    def generate_key(cls):
        raw = f"sms_{secrets.token_urlsafe(24)}"
        return raw, raw[:12]
