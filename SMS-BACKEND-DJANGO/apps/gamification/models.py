from django.db import models
from core.models import BaseModel, SchoolScopedModel


class Badge(SchoolScopedModel):
    name = models.CharField(max_length=150)
    description = models.TextField()
    icon = models.CharField(max_length=60, default="trophy")
    color = models.CharField(max_length=30, default="#FFD700")
    criteria = models.TextField(blank=True, default="")
    points = models.IntegerField(default=10)


class UserBadge(SchoolScopedModel):
    badge = models.ForeignKey(Badge, on_delete=models.CASCADE, related_name="awards")
    awarded_to = models.ForeignKey(
        "accounts.User", on_delete=models.CASCADE, related_name="user_badges"
    )
    awarded_to_model = models.CharField(max_length=20, default="Student")
    awarded_by = models.ForeignKey(
        "accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="badges_given"
    )
    reason = models.TextField(blank=True, default="")
    awarded_at = models.DateTimeField(auto_now_add=True)


class Challenge(SchoolScopedModel):
    class_name = models.CharField(max_length=100)
    section = models.CharField(max_length=20, blank=True, default="")
    question = models.TextField()
    answer = models.TextField()
    subject = models.CharField(max_length=150, blank=True, default="")
    points = models.IntegerField(default=5)
    posted_by = models.ForeignKey(
        "accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="posted_challenges"
    )
    expires_at = models.DateTimeField()
    is_active = models.BooleanField(default=True)


class ChallengeResponse(BaseModel):
    challenge = models.ForeignKey(Challenge, on_delete=models.CASCADE, related_name="responses")
    student = models.ForeignKey("accounts.StudentProfile", on_delete=models.CASCADE, related_name="challenge_responses")
    answer = models.TextField()
    is_correct = models.BooleanField(default=False)
    submitted_at = models.DateTimeField(auto_now_add=True)
    points_earned = models.IntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["challenge", "student"], name="uniq_challenge_student_response")
        ]
