import secrets
from django.db import models
from core.models import SchoolScopedModel


class Branch(SchoolScopedModel):
    name = models.CharField(max_length=150)
    code = models.CharField(max_length=40, blank=True, default="")
    address = models.TextField(blank=True, default="")
    phone = models.CharField(max_length=40, blank=True, default="")
    is_main = models.BooleanField(default=False)

    class Meta:
        unique_together = ("school", "name")
        ordering = ["-is_main", "name"]

    def __str__(self):
        return self.name


class TenantAPIKey(SchoolScopedModel):
    name = models.CharField(max_length=120)
    key_prefix = models.CharField(max_length=16, blank=True, default="")
    key_hash = models.CharField(max_length=128)
    is_active = models.BooleanField(default=True)
    last_used_at = models.DateTimeField(null=True, blank=True)

    @classmethod
    def generate_key(cls):
        raw = f"sms_{secrets.token_urlsafe(24)}"
        return raw, raw[:12]
