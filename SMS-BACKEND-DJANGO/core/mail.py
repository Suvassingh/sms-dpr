import logging
import os
import httpx
from django.conf import settings
from django.core.mail import send_mail

logger = logging.getLogger(__name__)


def _send(to: str, subject: str, html: str):
    if not to:
        return
    brevo_key = os.environ.get("BREVO_API_KEY", "").strip()
    if brevo_key:
        sender_email = (
            os.environ.get("BREVO_SENDER_EMAIL", "").strip()
            or getattr(settings, "DEFAULT_FROM_EMAIL", "")
            or settings.EMAIL_HOST_USER
        )
        sender_name = os.environ.get("BREVO_SENDER_NAME", "SajiloPathshala").strip() or "SajiloPathshala"
        try:
            resp = httpx.post(
                "https://api.brevo.com/v3/smtp/email",
                headers={
                    "api-key": brevo_key,
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                },
                json={
                    "sender": {"name": sender_name, "email": sender_email},
                    "to": [{"email": to}],
                    "subject": subject,
                    "htmlContent": html,
                },
                timeout=10.0,
            )
            if resp.status_code >= 400:
                logger.error("[Brevo error] status=%s body=%s", resp.status_code, resp.text)
        except Exception as exc:
            logger.error("[Brevo exception] to=%s err=%s", to, exc)
        return
    if not settings.EMAIL_HOST_USER:
        logger.info("[Mail skipped] to=%s subject=%s", to, subject)
        return
    send_mail(
        subject=subject,
        message="",
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[to],
        html_message=html,
        fail_silently=True,
    )


def send_otp_mail(to: str, otp: str):
    _send(
        to,
        "OTP Verification",
        f'<div style="font-family:sans-serif;padding:24px"><h2 style="color:#4F46E5">Your OTP</h2><h1 style="letter-spacing:8px">{otp}</h1><p>Valid 5 minutes.</p></div>',
    )


def send_credentials_mail(to: str, name: str, user_id: str, email: str, password: str):
    _send(
        to,
        "Your Account Credentials",
        f'<div style="font-family:sans-serif;padding:24px"><h2>Welcome {name}</h2><p>ID: <b>{user_id}</b></p><p>Email: <b>{email}</b></p><p>Password: <b>{password}</b></p><p style="color:red">Change password after login.</p></div>',
    )


def send_password_reset_mail(to: str, otp: str):
    _send(
        to,
        "Password Reset OTP",
        f'<div style="font-family:sans-serif;padding:24px"><h2>Reset OTP</h2><h1 style="letter-spacing:8px">{otp}</h1><p>Valid 5 minutes.</p></div>',
    )


def send_absent_alert_mail(to: str, name: str, date_str: str):
    _send(
        to,
        f"Absence Alert - {name}",
        f'<div style="font-family:sans-serif;padding:24px"><h2 style="color:red">Absence Alert</h2><p>Your child <b>{name}</b> was absent on <b>{date_str}</b>.</p></div>',
    )


def send_invitation_mail(to: str, name: str, school_name: str, role: str, invite_url: str):
    _send(
        to,
        f"Invitation to join {school_name}",
        (
            f'<div style="font-family:sans-serif;padding:24px">'
            f"<h2>Hello {name},</h2>"
            f"<p>You have been invited to join <b>{school_name}</b> as <b>{role}</b>.</p>"
            f'<p><a href="{invite_url}" style="display:inline-block;padding:10px 18px;background:#F97316;color:#fff;text-decoration:none;border-radius:6px">Accept Invitation</a></p>'
            f"<p style='font-size:12px;color:#666'>Or copy link: {invite_url}</p>"
            f"</div>"
        ),
    )
