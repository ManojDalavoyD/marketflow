import smtplib
from email.message import EmailMessage
from typing import Any, Protocol

import boto3
import httpx
import structlog

from app.core.config import get_settings

logger = structlog.get_logger(__name__)


class NotificationBackend(Protocol):
    def send_email(self, to_email: str, subject: str, body: str) -> bool: ...
    def send_teams(self, title: str, message: str) -> None: ...


class DefaultNotificationBackend:
    """SMTP (MailHog locally) or AWS SES (Free Tier in AWS) + optional Teams webhook."""

    def send_email(self, to_email: str, subject: str, body: str) -> bool:
        settings = get_settings()
        if settings.notification_backend.lower() == "ses":
            try:
                ses = boto3.client("ses", region_name=settings.ses_region)
                ses.send_email(
                    Source=settings.smtp_from,
                    Destination={"ToAddresses": [to_email]},
                    Message={
                        "Subject": {"Data": subject, "Charset": "UTF-8"},
                        "Body": {"Text": {"Data": body, "Charset": "UTF-8"}},
                    },
                )
                return True
            except Exception as exc:
                logger.warning("notification.ses_failed", to=to_email, error=str(exc))
                return False

        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = settings.smtp_from
        msg["To"] = to_email
        msg.set_content(body)
        try:
            with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=5) as server:
                server.send_message(msg)
            return True
        except Exception as exc:
            logger.warning("notification.email_failed", to=to_email, error=str(exc))
            return False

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
) -> bool:
    """Dispatch run completion, tolerance breach, or failure notification."""
    notifier = backend or get_notification_backend()
    subject = f"[MarketFlow] Run #{run_id} ({partner_code}) -> {status}"
    body = f"Run #{run_id} for partner {partner_code} transitioned to {status}.\n\nDetails: {detail}"
    sent = False
    if to_email:
        sent = notifier.send_email(to_email, subject, body)
    notifier.send_teams(subject, body)
    return sent


def notify_dbm_and_partner(
    *,
    partner_email: str | None,
    dbm_email: str | None,
    run_id: int,
    partner_code: str,
    campaign_code: str,
    status: str,
    total_in: int,
    total_mailable: int,
    total_rejected: int,
    stage_breakdown: list[dict[str, Any]],
    ai_summary: dict[str, Any] | None = None,
    stop_reason: str | None = None,
    backend: NotificationBackend | None = None,
) -> bool:
    """Send detailed stage-by-stage filtering & rejection report to Partner and DBM Team."""
    notifier = backend or get_notification_backend()
    subject = f"[MarketFlow DBM Report] Run #{run_id} ({partner_code} / {campaign_code}) - {status}"

    lines = [
        f"MarketFlow Job Filtering Report — Run #{run_id}",
        f"Partner: {partner_code} | Campaign: {campaign_code} | Status: {status}",
        f"Summary: Total In={total_in}, Accepted (Mailable)={total_mailable}, Rejected={total_rejected}",
        "",
    ]
    if stop_reason:
        lines.append(f"THRESHOLD ALERT / RETURN REASON: {stop_reason}")
        lines.append("")

    lines.append("Stage-by-Stage Filtering & Rejection Reasons:")
    for st in stage_breakdown:
        reasons = st.get("reason_counts") or {}
        reason_str = ", ".join(f"{k}={v}" for k, v in reasons.items()) if reasons else "None"
        lines.append(
            f"  - {st['step_name']}: in={st['in_count']}, passed={st['passed_count']}, "
            f"rejected={st['rejected_count']} [{st['tolerance_status']}] | Reasons: {reason_str}"
        )

    if ai_summary:
        lines.extend(
            [
                "",
                "AI Conversion Propensity Forecast:",
                f"  - Likely Converters: {ai_summary.get('likely_converters', 0)} / "
                f"{ai_summary.get('evaluated_mailable_count', 0)} "
                f"(Predicted Rate: {ai_summary.get('predicted_conversion_rate_pct', 0)}%)",
                f"  - Tiers: HIGH={ai_summary.get('high_tier_count', 0)}, "
                f"MEDIUM={ai_summary.get('medium_tier_count', 0)}, LOW={ai_summary.get('low_tier_count', 0)}",
            ]
        )

    body = "\n".join(lines)
    any_sent = False
    for recipient in {e for e in (partner_email, dbm_email) if e}:
        if notifier.send_email(recipient, subject, body):
            any_sent = True
    notifier.send_teams(subject, body)
    return any_sent
