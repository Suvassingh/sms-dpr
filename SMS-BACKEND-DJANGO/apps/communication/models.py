from django.db import models
from django.utils import timezone
from core.models import BaseModel, SchoolScopedModel


class Notice(SchoolScopedModel):
    CATEGORY_CHOICES = [
        ("general", "general"),
        ("exam", "exam"),
        ("fee", "fee"),
        ("holiday", "holiday"),
        ("event", "event"),
        ("urgent", "urgent"),
        ("other", "other"),
    ]
    title = models.CharField(max_length=255)
    content = models.TextField()
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default="general")
    target_roles = models.JSONField(default=list, blank=True)
    target_class = models.CharField(max_length=100, blank=True, default="")
    posted_by = models.ForeignKey(
        "accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="notices"
    )
    is_urgent = models.BooleanField(default=False)
    is_pinned = models.BooleanField(default=False)
    expiry_date = models.DateTimeField(null=True, blank=True)
    views = models.PositiveIntegerField(default=0)


class Event(SchoolScopedModel):
    TYPE_CHOICES = [
        ("holiday", "holiday"),
        ("exam", "exam"),
        ("sports", "sports"),
        ("cultural", "cultural"),
        ("meeting", "meeting"),
        ("other", "other"),
    ]
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True, default="")
    start_date = models.DateTimeField()
    end_date = models.DateTimeField()
    event_type = models.CharField(max_length=20, choices=TYPE_CHOICES, default="other")
    target_class = models.CharField(max_length=100, blank=True, default="all")
    venue = models.CharField(max_length=255, blank=True, default="")
    created_by = models.ForeignKey(
        "accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="events"
    )
    is_public = models.BooleanField(default=True)
    color = models.CharField(max_length=30, default="#4F46E5")


class Conversation(SchoolScopedModel):
    last_message = models.TextField(blank=True, default="")
    last_message_at = models.DateTimeField(default=timezone.now)
    last_sender_id = models.UUIDField(null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=["school", "-last_message_at"])]


class ConversationParticipant(BaseModel):
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name="participants")
    user = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="chat_participations")
    role = models.CharField(max_length=20)
    name = models.CharField(max_length=255)
    unread = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["conversation", "user"], name="uniq_conversation_participant")
        ]


class Message(SchoolScopedModel):
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name="messages")
    sender = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="sent_messages")
    sender_role = models.CharField(max_length=20)
    sender_name = models.CharField(max_length=255)
    text = models.CharField(max_length=2000)
    read = models.BooleanField(default=False)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=["conversation", "created_at"])]


class Notification(SchoolScopedModel):
    CHANNEL_CHOICES = [
        ("in_app", "In-App"),
        ("email", "Email"),
        ("sms", "SMS"),
    ]
    user = models.ForeignKey(
        "accounts.User", on_delete=models.CASCADE, related_name="notifications", null=True, blank=True
    )
    title = models.CharField(max_length=255)
    message = models.TextField()
    category = models.CharField(max_length=50, default="general")
    channel = models.CharField(max_length=20, choices=CHANNEL_CHOICES, default="in_app")
    is_read = models.BooleanField(default=False)
    read_at = models.DateTimeField(null=True, blank=True)
    link = models.CharField(max_length=300, blank=True, default="")

    class Meta:
        ordering = ["-created_at"]


class NotificationTemplate(SchoolScopedModel):
    CHANNEL_CHOICES = [
        ("in_app", "In-App"),
        ("email", "Email"),
        ("sms", "SMS"),
    ]
    name = models.CharField(max_length=120)
    code = models.CharField(max_length=80)
    channel = models.CharField(max_length=20, choices=CHANNEL_CHOICES, default="in_app")
    subject = models.CharField(max_length=255, blank=True, default="")
    body = models.TextField(help_text="Supports {{variable}} placeholders")
    is_active = models.BooleanField(default=True)

    class Meta:
        unique_together = ("school", "code")
        ordering = ["name"]


class NotificationProviderConfig(SchoolScopedModel):
    EMAIL_PROVIDERS = [
        ("smtp", "SMTP"),
        ("sendgrid", "SendGrid"),
        ("console", "Console / Dev"),
    ]
    SMS_PROVIDERS = [
        ("sparrow", "Sparrow SMS"),
        ("twilio", "Twilio"),
        ("msg91", "MSG91"),
        ("sandbox", "Sandbox / Console"),
    ]
    email_enabled = models.BooleanField(default=True)
    email_provider = models.CharField(max_length=30, choices=EMAIL_PROVIDERS, default="smtp")
    smtp_host = models.CharField(max_length=255, blank=True, default="")
    smtp_port = models.PositiveIntegerField(default=587)
    smtp_user = models.CharField(max_length=255, blank=True, default="")
    smtp_password = models.CharField(max_length=255, blank=True, default="")
    from_email = models.CharField(max_length=255, blank=True, default="")

    sms_enabled = models.BooleanField(default=False)
    sms_provider = models.CharField(max_length=30, choices=SMS_PROVIDERS, default="sparrow")
    sms_api_key = models.CharField(max_length=255, blank=True, default="")
    sms_api_secret = models.CharField(max_length=255, blank=True, default="")
    sms_sender_id = models.CharField(max_length=60, blank=True, default="")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["school"], name="uniq_school_notif_provider_cfg")]
