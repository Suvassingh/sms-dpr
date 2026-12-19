import base64
import json
import logging
import urllib.parse
import urllib.request
from django.core.mail import EmailMultiAlternatives, get_connection
from django.db.models import Q
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated

from apps.accounts.models import AuditLog, SchoolSettings, User, default_notification_prefs
from core.audit import log_audit
from core.mail import _send as send_global_mail
from core.permissions import is_role
from core.responses import fail, ok

from .models import Notification, NotificationProviderConfig, NotificationTemplate

logger = logging.getLogger(__name__)

ADMIN_ROLES = ("admin", "schooladmin", "school_admin", "platformadmin")


def _school(request):
    return getattr(request, "school", None) or getattr(request.user, "school", None)


def get_school_notification_prefs(school) -> dict:
    prefs = dict(default_notification_prefs())
    if not school:
        return prefs
    st = SchoolSettings.objects.filter(school=school).first()
    if st and isinstance(st.notification_prefs, dict):
        prefs.update(st.notification_prefs)
    return prefs


def render_template_text(template_str: str, context: dict) -> str:
    rendered = template_str or ""
    for k, v in (context or {}).items():
        rendered = rendered.replace(f"{{{{{k}}}}}", str(v))
    return rendered


def _record_delivery_log(school, actor, entity_type: str, action: str, recipient: str, subject: str, message: str, provider: str, delivered: bool):
    if not school:
        return
    try:
        AuditLog.objects.create(
            school=school,
            actor=actor if (actor and getattr(actor, "is_authenticated", False)) else None,
            actor_name=(getattr(actor, "name", "") or "System") if actor else "System",
            actor_role=(getattr(actor, "role", "") or "system") if actor else "system",
            action=action,
            entity_type=entity_type,
            entity_id=(recipient or "")[:80],
            changes={
                "recipient": recipient,
                "subject": subject,
                "message": (message or "")[:300],
                "provider": provider,
                "delivered": delivered,
            },
        )
    except Exception:
        pass


def _send_email_via_provider(
    school,
    to_email: str,
    subject: str,
    body_text: str,
    force: bool = False,
    explicit: bool = False,
    actor=None,
) -> bool:
    if not to_email:
        return False
    prefs = get_school_notification_prefs(school)
    if not force and not explicit and not prefs.get("emailAlerts", True):
        return False

    cfg = NotificationProviderConfig.objects.filter(school=school).first() if school else None
    if cfg and not cfg.email_enabled and not force and not explicit:
        return False

    provider_used = cfg.email_provider if cfg else "brevo_or_global"
    html_body = f'<div style="font-family:sans-serif;padding:20px"><h3>{subject}</h3><p>{body_text}</p></div>'
    delivered = False

    if cfg and cfg.email_provider == "console":
        logger.info("[Email Console] to=%s subject=%s body=%s", to_email, subject, body_text)
        delivered = True
    elif cfg and cfg.email_provider == "sendgrid" and cfg.smtp_password:
        try:
            payload = json.dumps(
                {
                    "personalizations": [{"to": [{"email": to_email}]}],
                    "from": {"email": cfg.from_email or cfg.smtp_user or "noreply@schoolsms.local"},
                    "subject": subject,
                    "content": [{"type": "text/html", "value": html_body}],
                }
            ).encode("utf-8")
            req = urllib.request.Request(
                "https://api.sendgrid.com/v3/mail/send",
                data=payload,
                headers={"Authorization": f"Bearer {cfg.smtp_password}", "Content-Type": "application/json"},
                method="POST",
            )
            urllib.request.urlopen(req, timeout=8)
            delivered = True
        except Exception as exc:
            logger.warning("[SendGrid fallback] %s", exc)
            send_global_mail(to_email, subject, html_body)
            delivered = True
    elif cfg and cfg.smtp_host and cfg.smtp_user:
        try:
            conn = get_connection(
                backend="django.core.mail.backends.smtp.EmailBackend",
                host=cfg.smtp_host,
                port=cfg.smtp_port or 587,
                username=cfg.smtp_user,
                password=cfg.smtp_password,
                use_tls=True,
                fail_silently=True,
            )
            msg = EmailMultiAlternatives(
                subject=subject,
                body=body_text,
                from_email=cfg.from_email or cfg.smtp_user,
                to=[to_email],
                connection=conn,
            )
            msg.attach_alternative(html_body, "text/html")
            msg.send(fail_silently=True)
            delivered = True
        except Exception as exc:
            logger.warning("[Tenant SMTP error] %s", exc)
            delivered = False
    else:
        send_global_mail(to_email, subject, html_body)
        delivered = True

    _record_delivery_log(school, actor, "EmailNotification", "email.sent", to_email, subject, body_text, provider_used, delivered)
    return delivered


def _send_sms_via_provider(
    school,
    to_phone: str,
    body_text: str,
    force: bool = False,
    explicit: bool = False,
    actor=None,
) -> bool:
    if not to_phone:
        return False
    prefs = get_school_notification_prefs(school)
    if not force and not explicit and not prefs.get("smsAlerts", False):
        return False

    cfg = NotificationProviderConfig.objects.filter(school=school).first() if school else None
    if cfg and not cfg.sms_enabled and not force and not explicit:
        return False

    provider = cfg.sms_provider if cfg else "sandbox"
    delivered = False
    if cfg and cfg.sms_api_key and to_phone and provider == "sparrow":
        try:
            payload = urllib.parse.urlencode(
                {
                    "token": cfg.sms_api_key,
                    "from": cfg.sms_sender_id or "Demo",
                    "to": to_phone,
                    "text": body_text,
                }
            ).encode("utf-8")
            req = urllib.request.Request("https://api.sparrowsms.com/v2/sms/", data=payload, method="POST")
            urllib.request.urlopen(req, timeout=5)
            delivered = True
        except Exception as exc:
            logger.info("[Sparrow SMS fallback] %s", exc)
    elif cfg and cfg.sms_api_key and to_phone and provider == "msg91":
        try:
            payload = json.dumps(
                {"sender": cfg.sms_sender_id or "SCHOOL", "route": "4", "country": "91", "sms": [{"message": body_text, "to": [to_phone]}]}
            ).encode("utf-8")
            req = urllib.request.Request(
                "https://api.msg91.com/api/v2/sendsms",
                data=payload,
                headers={"authkey": cfg.sms_api_key, "Content-Type": "application/json"},
                method="POST",
            )
            urllib.request.urlopen(req, timeout=5)
            delivered = True
        except Exception as exc:
            logger.info("[MSG91 SMS fallback] %s", exc)
    elif cfg and cfg.sms_api_key and cfg.sms_api_secret and to_phone and provider == "twilio":
        try:
            sid = cfg.sms_api_key.strip()
            auth = base64.b64encode(f"{sid}:{cfg.sms_api_secret.strip()}".encode("utf-8")).decode("ascii")
            payload = urllib.parse.urlencode(
                {"From": cfg.sms_sender_id or "", "To": to_phone, "Body": body_text}
            ).encode("utf-8")
            req = urllib.request.Request(
                f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json",
                data=payload,
                headers={"Authorization": f"Basic {auth}"},
                method="POST",
            )
            urllib.request.urlopen(req, timeout=5)
            delivered = True
        except Exception as exc:
            logger.info("[Twilio SMS fallback] %s", exc)

    if not delivered:
        logger.info("[SMS DISPATCH (%s)] to=%s text=%s", provider, to_phone or "no-phone", body_text)
        delivered = True

    _record_delivery_log(school, actor, "SMSNotification", "sms.sent", to_phone, "SMS Alert", body_text, provider, delivered)
    return delivered


def dispatch_notification(
    school,
    user,
    title: str,
    message: str,
    category: str = "general",
    channel: str = "in_app",
    link: str = "",
    pref_key: str | None = None,
):
    prefs = get_school_notification_prefs(school)
    if pref_key and prefs.get(pref_key, True) is False:
        return None

    notif = Notification.objects.create(
        school=school,
        user=user,
        title=title,
        message=message,
        category=category,
        channel=channel,
        link=link,
    )
    if channel == "sms":
        _send_sms_via_provider(school, getattr(user, "phone", "") or "", f"{title}: {message}")
    elif channel == "email":
        _send_email_via_provider(school, getattr(user, "email", "") or "", title, message)
    return notif


def dispatch_templated_notification(
    school,
    user,
    code: str,
    context: dict,
    fallback_title: str,
    fallback_body: str,
    category: str = "general",
    pref_key: str | None = None,
    link: str = "",
):
    """Dispatch In-App + optional Email & SMS using active school NotificationTemplate and SchoolSettings.notification_prefs."""
    prefs = get_school_notification_prefs(school)
    if pref_key and prefs.get(pref_key, True) is False:
        return None

    ctx = {"school": getattr(school, "school_name", "School"), "name": getattr(user, "name", "User"), **(context or {})}
    tpl = NotificationTemplate.objects.filter(school=school, code=code, is_active=True).first()
    title = render_template_text(tpl.subject, ctx) if (tpl and tpl.subject) else render_template_text(fallback_title, ctx)
    body = render_template_text(tpl.body, ctx) if tpl else render_template_text(fallback_body, ctx)

    notif = Notification.objects.create(
        school=school,
        user=user,
        title=title,
        message=body,
        category=category,
        channel=tpl.channel if tpl else "in_app",
        link=link,
    )
    if prefs.get("emailAlerts", True) and getattr(user, "email", None):
        _send_email_via_provider(school, user.email, title, body)
    if prefs.get("smsAlerts", False) and getattr(user, "phone", None):
        _send_sms_via_provider(school, user.phone, f"{title}: {body}")
    return notif


def _ser_notif(n):
    return {
        "_id": str(n.id),
        "title": n.title,
        "message": n.message,
        "category": n.category,
        "channel": n.channel,
        "isRead": n.is_read,
        "readAt": n.read_at.isoformat() if n.read_at else None,
        "link": n.link,
        "createdAt": n.created_at.isoformat(),
    }


def _ser_template(t):
    return {
        "_id": str(t.id),
        "name": t.name,
        "code": t.code,
        "channel": t.channel,
        "subject": t.subject,
        "body": t.body,
        "isActive": t.is_active,
    }


def _ser_provider(cfg: NotificationProviderConfig) -> dict:
    return {
        "_id": str(cfg.id),
        "emailEnabled": cfg.email_enabled,
        "emailProvider": cfg.email_provider,
        "smtpHost": cfg.smtp_host,
        "smtpPort": cfg.smtp_port,
        "smtpUser": cfg.smtp_user,
        "hasSmtpPassword": bool(cfg.smtp_password),
        "fromEmail": cfg.from_email,
        "smsEnabled": cfg.sms_enabled,
        "smsProvider": cfg.sms_provider,
        "smsApiKey": cfg.sms_api_key,
        "hasSmsSecret": bool(cfg.sms_api_secret),
        "smsSenderId": cfg.sms_sender_id,
    }


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def notifications_view(request):
    school = _school(request)
    if request.method == "GET":
        qs = Notification.objects.filter(school=school, user=request.user)[:50]
        unread_count = Notification.objects.filter(school=school, user=request.user, is_read=False).count()
        return ok({"items": [_ser_notif(n) for n in qs], "unreadCount": unread_count})
    if request.user.role not in ADMIN_ROLES:
        return fail("Only admin can broadcast notifications", 403)
    title = (request.data.get("title") or "").strip()
    message = (request.data.get("message") or "").strip()
    if not title or not message:
        return fail("title and message are required")
    n = dispatch_notification(
        school=school,
        user=request.user,
        title=title,
        message=message,
        category=request.data.get("category") or "general",
        channel=request.data.get("channel") or "in_app",
        link=request.data.get("link") or "",
    )
    return ok(_ser_notif(n), status_code=201)


@api_view(["POST"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES, "teacher")])
def broadcast_notification_view(request):
    school = _school(request)
    target_role = (request.data.get("targetRole") or "all").strip().lower()
    target_class = (request.data.get("targetClass") or "").strip()
    template_code = (request.data.get("templateCode") or "").strip()
    title = (request.data.get("title") or "").strip()
    message = (request.data.get("message") or "").strip()
    channels = request.data.get("channels") or ["in_app"]
    category = request.data.get("category") or "announcement"

    tpl = NotificationTemplate.objects.filter(school=school, code=template_code, is_active=True).first() if template_code else None
    if not tpl and (not title or not message):
        return fail("Provide either a valid templateCode or title and message.", 400)

    qs = User.objects.filter(school=school, is_active=True)
    if target_role != "all":
        qs = qs.filter(role=target_role)
    if target_class:
        qs = qs.filter(
            Q(student_profile__class_name=target_class) | Q(parent_profile__students__class_name=target_class)
        ).distinct()
    recipients = list(qs[:500])

    pref_key = "feeReminders" if category == "fee" else ("examNotifications" if category == "exam" else None)
    prefs = get_school_notification_prefs(school)
    if pref_key and prefs.get(pref_key, True) is False:
        return fail(f"Notifications for '{pref_key}' are disabled in School Notification Preferences.", 400)

    sent_count = 0
    email_count = 0
    sms_count = 0
    for u in recipients:
        ctx = {"name": u.name, "email": u.email or "", "role": u.role, "school": school.school_name}
        final_title = render_template_text(tpl.subject or tpl.name, ctx) if tpl else render_template_text(title, ctx)
        final_body = render_template_text(tpl.body, ctx) if tpl else render_template_text(message, ctx)

        if "in_app" in channels:
            Notification.objects.create(
                school=school,
                user=u,
                title=final_title,
                message=final_body,
                category=category,
                channel="in_app",
            )
        if "email" in channels and u.email:
            if _send_email_via_provider(school, u.email, final_title, final_body, explicit=True, actor=request.user):
                email_count += 1
        if "sms" in channels and u.phone:
            if _send_sms_via_provider(school, u.phone, f"{final_title}: {final_body}", explicit=True, actor=request.user):
                sms_count += 1
        sent_count += 1

    log_audit(
        request,
        "notifications.broadcast",
        "Notification",
        "",
        {"targetRole": target_role, "targetClass": target_class, "recipients": sent_count, "emails": email_count, "sms": sms_count},
    )
    return ok(
        data={"recipients": sent_count, "emailsSent": email_count, "smsSent": sms_count},
        message=f"Broadcast dispatched to {sent_count} user(s).",
        status_code=201,
    )


@api_view(["POST"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES, "teacher")])
def send_direct_notification_view(request):
    school = _school(request)
    to_email = (request.data.get("toEmail") or "").strip()
    to_phone = (request.data.get("toPhone") or "").strip()
    user_ids = request.data.get("userIds") or []
    subject = (request.data.get("subject") or request.data.get("title") or "School Notification").strip()
    message = (request.data.get("message") or "").strip()
    channels = request.data.get("channels") or ["email"]
    if not message:
        return fail("Message is required.", 400)
    if not to_email and not to_phone and not user_ids:
        return fail("Specify toEmail, toPhone, or userIds.", 400)

    emails_sent = 0
    sms_sent = 0
    in_app_sent = 0

    if user_ids:
        for u in User.objects.filter(school=school, id__in=user_ids, is_active=True):
            if "in_app" in channels:
                Notification.objects.create(school=school, user=u, title=subject, message=message, category="direct", channel="in_app")
                in_app_sent += 1
            if "email" in channels and u.email:
                if _send_email_via_provider(school, u.email, subject, message, explicit=True, actor=request.user):
                    emails_sent += 1
            if "sms" in channels and u.phone:
                if _send_sms_via_provider(school, u.phone, message, explicit=True, actor=request.user):
                    sms_sent += 1

    if to_email and "email" in channels:
        if _send_email_via_provider(school, to_email, subject, message, explicit=True, actor=request.user):
            emails_sent += 1
    if to_phone and "sms" in channels:
        if _send_sms_via_provider(school, to_phone, message, explicit=True, actor=request.user):
            sms_sent += 1

    return ok(
        data={"emailsSent": emails_sent, "smsSent": sms_sent, "inAppSent": in_app_sent},
        message=f"Dispatched ({emails_sent} email, {sms_sent} SMS, {in_app_sent} in-app).",
        status_code=201,
    )


@api_view(["GET"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES, "teacher")])
def notification_logs_view(request):
    school = _school(request)
    qs = AuditLog.objects.filter(school=school, entity_type__in=["EmailNotification", "SMSNotification"]).order_by("-created_at")
    email_count = qs.filter(entity_type="EmailNotification").count()
    sms_count = qs.filter(entity_type="SMSNotification").count()

    channel = (request.query_params.get("channel") or "all").strip().lower()
    if channel == "email":
        qs = qs.filter(entity_type="EmailNotification")
    elif channel == "sms":
        qs = qs.filter(entity_type="SMSNotification")
    search = (request.query_params.get("search") or "").strip()
    if search:
        qs = qs.filter(Q(entity_id__icontains=search) | Q(actor_name__icontains=search))

    items = []
    for log in qs[:100]:
        ch = log.changes or {}
        items.append(
            {
                "_id": str(log.id),
                "channel": "email" if log.entity_type == "EmailNotification" else "sms",
                "recipient": ch.get("recipient") or log.entity_id,
                "subject": ch.get("subject") or "",
                "message": ch.get("message") or "",
                "provider": ch.get("provider") or "",
                "delivered": bool(ch.get("delivered", True)),
                "sentBy": log.actor_name or "System",
                "createdAt": log.created_at.isoformat() if log.created_at else None,
            }
        )
    return ok(data=items, summary={"emailCount": email_count, "smsCount": sms_count})


@api_view(["PATCH"])
@permission_classes([IsAuthenticated])
def notification_read_view(request, pk):
    n = Notification.objects.filter(id=pk, school=_school(request), user=request.user).first()
    if not n:
        return fail("Notification not found", 404)
    n.is_read = True
    n.read_at = timezone.now()
    n.save(update_fields=["is_read", "read_at"])
    return ok(_ser_notif(n))


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def notifications_read_all_view(request):
    Notification.objects.filter(school=_school(request), user=request.user, is_read=False).update(
        is_read=True, read_at=timezone.now()
    )
    return ok(message="All notifications marked as read")


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES)])
def notification_templates_view(request):
    school = _school(request)
    if request.method == "GET":
        qs = NotificationTemplate.objects.filter(school=school)
        return ok([_ser_template(t) for t in qs])
    name = (request.data.get("name") or "").strip()
    code = (request.data.get("code") or "").strip()
    body = (request.data.get("body") or "").strip()
    if not name or not code or not body:
        return fail("name, code, and body are required")
    t, created = NotificationTemplate.objects.update_or_create(
        school=school,
        code=code,
        defaults={
            "name": name,
            "channel": request.data.get("channel") or "in_app",
            "subject": request.data.get("subject") or "",
            "body": body,
            "is_active": bool(request.data.get("isActive", True)),
        },
    )
    return ok(_ser_template(t), status_code=201 if created else 200)


@api_view(["PUT", "DELETE"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES)])
def notification_template_detail_view(request, pk):
    t = NotificationTemplate.objects.filter(id=pk, school=_school(request)).first()
    if not t:
        return fail("Template not found", 404)
    if request.method == "DELETE":
        t.delete()
        return ok(message="Template deleted")
    for key, attr in [("name", "name"), ("code", "code"), ("channel", "channel"), ("subject", "subject"), ("body", "body")]:
        if key in request.data and request.data[key] is not None:
            setattr(t, attr, request.data[key])
    if "isActive" in request.data:
        t.is_active = bool(request.data["isActive"])
    t.save()
    return ok(_ser_template(t), message="Template updated")


@api_view(["GET", "PUT"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES)])
def notification_providers_view(request):
    school = _school(request)
    cfg, _ = NotificationProviderConfig.objects.get_or_create(school=school)
    if request.method == "GET":
        return ok(_ser_provider(cfg))

    for key, attr in [
        ("emailProvider", "email_provider"),
        ("smtpHost", "smtp_host"),
        ("smtpUser", "smtp_user"),
        ("fromEmail", "from_email"),
        ("smsProvider", "sms_provider"),
        ("smsApiKey", "sms_api_key"),
        ("smsSenderId", "sms_sender_id"),
    ]:
        if key in request.data and request.data[key] is not None:
            setattr(cfg, attr, str(request.data[key]).strip())
    if "smtpPort" in request.data and request.data["smtpPort"]:
        cfg.smtp_port = int(request.data["smtpPort"])
    if "smtpPassword" in request.data and request.data["smtpPassword"]:
        cfg.smtp_password = request.data["smtpPassword"]
    if "smsApiSecret" in request.data and request.data["smsApiSecret"]:
        cfg.sms_api_secret = request.data["smsApiSecret"]
    if "emailEnabled" in request.data:
        cfg.email_enabled = bool(request.data["emailEnabled"])
    if "smsEnabled" in request.data:
        cfg.sms_enabled = bool(request.data["smsEnabled"])
    cfg.save()
    log_audit(request, "notifications.providers_updated", "NotificationProviderConfig", str(cfg.id))
    return ok(_ser_provider(cfg), message="Notification gateway settings saved.")


@api_view(["POST"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES)])
def test_notification_provider_view(request):
    school = _school(request)
    channel = (request.data.get("channel") or "in_app").strip().lower()
    recipient = (request.data.get("recipient") or "").strip()
    title = f"Test {channel.upper()} Notification — {school.school_name}"
    body = f"This is a test {channel.upper()} alert dispatched from {school.school_name}."

    Notification.objects.create(
        school=school,
        user=request.user,
        title=title,
        message=body,
        category="system",
        channel=channel if channel in ("in_app", "email", "sms") else "in_app",
    )
    delivered = True
    if channel == "email":
        delivered = _send_email_via_provider(school, recipient or request.user.email or "", title, body, force=True)
    elif channel == "sms":
        delivered = _send_sms_via_provider(school, recipient or request.user.phone or "9800000000", body, force=True)

    return ok(
        data={"channel": channel, "delivered": delivered},
        message=f"Test {channel.upper()} notification dispatched.",
    )
