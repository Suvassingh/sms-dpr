import uuid
from django.db import models


class BaseModel(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class SchoolScopedModel(BaseModel):
    school = models.ForeignKey(
        "accounts.School",
        on_delete=models.CASCADE,
        related_name="%(app_label)s_%(class)s_set",
    )

    class Meta:
        abstract = True


class SchoolScopedQuerysetMixin:
    def get_queryset(self):
        qs = super().get_queryset()
        school = getattr(self.request, "school", None)
        if school is not None:
            return qs.filter(school=school)
        return qs.none()
