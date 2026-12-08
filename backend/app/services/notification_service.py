import smtplib
from email.message import EmailMessage
from typing import Protocol

import httpx
import structlog

from app.core.config import get_settings

logger = structlog.get_logger(__name__)


class NotificationBackend(Protocol):
    def send_email(self, to_email: str, subject: str, body: str) -> None: ...
    def send_teams(self, title: str, message: str) -> None: ...


class DefaultNotificationBackend:
    """SMTP (MailHog locally / SES in AWS) + optional Microsoft Teams webhook."""

    def send_email(self, to_email: str, subject: str, body: str) -> None:
        settings = get_settings()
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = settings.smtp_from
        msg["To"] = to_email
        msg.set_content(body)
        try:
            with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=5) as server:
                server.send_message(msg)
        except Exception as exc:
            logger.warning("notification.email_failed", to=to_email, error=str(exc))

    def send_teams(self, title: str, message: str) -> None:
        settings = get_settings()
        if not settings.teams_webhook_url:
            return
        try:
            httpx.post(
                settings.teams_webhook_url,
                json={"text": f"**{title}**\n\n{message}"},
                timeout=5.0,
            )
        except Exception as exc:
            logger.warning("notification.teams_failed", error=str(exc))


def get_notification_backend() -> NotificationBackend:
    return DefaultNotificationBackend()


def notify_run_event(
    *,
    to_email: str | None,
    run_id: int,
    partner_code: str,
    status: str,
    detail: str,
    backend: NotificationBackend | None = None,
) -> None:
    """Dispatch run completion, tolerance breach, or failure notification."""
    notifier = backend or get_notification_backend()
    subject = f"[MarketFlow] Run #{run_id} ({partner_code}) -> {status}"
    body = f"Run #{run_id} for partner {partner_code} transitioned to {status}.\n\nDetails: {detail}"
    if to_email:
        notifier.send_email(to_email, subject, body)
    notifier.send_teams(subject, body)
