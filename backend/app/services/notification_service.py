import html
import smtplib
from email.message import EmailMessage
from typing import Any, Protocol

import boto3
import httpx
import structlog

from app.core.config import get_settings
from app.pipeline.reason_codes import explain_reason_code

logger = structlog.get_logger(__name__)

_STAGE_DISPLAY: dict[str, str] = {
    "intake": "1. Intake & Mapping",
    "validation": "2. Data Validation",
    "postal_cass": "3. CASS & DPV",
    "postal_ncoa": "4. NCOA Movers",
    "deduplication": "5. Deduplication",
    "suppression": "6. Suppression & State Rules",
    "selection": "7. Selection & AI",
}


class NotificationBackend(Protocol):
    def send_email(self, to_email: str, subject: str, body: str) -> bool: ...
    def send_teams(self, title: str, message: str) -> None: ...


class DefaultNotificationBackend:
    """SMTP (MailHog locally) or AWS SES (Free Tier in AWS) + optional Teams webhook."""

    def send_email(
        self,
        to_email: str,
        subject: str,
        body: str,
        html_body: str | None = None,
        attachments: list[tuple[str, bytes]] | None = None,
    ) -> bool:
        settings = get_settings()
        if settings.notification_backend.lower() == "ses":
            try:
                ses = boto3.client("ses", region_name=settings.ses_region)
                if attachments:
                    raw_msg = EmailMessage()
                    raw_msg["Subject"] = subject
                    raw_msg["From"] = settings.smtp_from
                    raw_msg["To"] = to_email
                    raw_msg.set_content(body)
                    if html_body:
                        raw_msg.add_alternative(html_body, subtype="html")
                    for fname, data in attachments:
                        raw_msg.add_attachment(data, maintype="application", subtype="pdf", filename=fname)
                    ses.send_raw_email(
                        Source=settings.smtp_from,
                        Destinations=[to_email],
                        RawMessage={"Data": raw_msg.as_bytes()},
                    )
                    return True
                msg_body: dict[str, Any] = {"Text": {"Data": body, "Charset": "UTF-8"}}
                if html_body:
                    msg_body["Html"] = {"Data": html_body, "Charset": "UTF-8"}
                ses.send_email(
                    Source=settings.smtp_from,
                    Destination={"ToAddresses": [to_email]},
                    Message={
                        "Subject": {"Data": subject, "Charset": "UTF-8"},
                        "Body": msg_body,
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
        if html_body:
            msg.add_alternative(html_body, subtype="html")
        for fname, data in attachments or []:
            msg.add_attachment(data, maintype="application", subtype="pdf", filename=fname)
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


def _dispatch_email(
    notifier: NotificationBackend,
    recipient: str,
    subject: str,
    text_body: str,
    html_body: str | None = None,
    attachments: list[tuple[str, bytes]] | None = None,
) -> bool:
    if (html_body or attachments) and isinstance(notifier, DefaultNotificationBackend):
        return notifier.send_email(recipient, subject, text_body, html_body=html_body, attachments=attachments)
    return notifier.send_email(recipient, subject, text_body)


def _wrap_html_email(title: str, subtitle: str, content_html: str) -> str:
    return f"""<!DOCTYPE html>
<html>
<body style="margin:0;padding:24px;background:#F1F5F9;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Arial,sans-serif;color:#0F172A;">
  <div style="max-width:680px;margin:0 auto;background:#FFFFFF;border:1px solid #E2E8F0;border-radius:10px;overflow:hidden;">
    <div style="background:#0A2540;color:#FFFFFF;padding:20px 24px;">
      <div style="font-size:12px;letter-spacing:0.06em;text-transform:uppercase;color:#93C5FD;font-weight:600;">MarketFlow · LBG Direct Mail Operations</div>
      <div style="font-size:20px;font-weight:700;margin-top:4px;">{html.escape(title)}</div>
      <div style="font-size:13px;color:#CBD5E1;margin-top:2px;">{html.escape(subtitle)}</div>
    </div>
    <div style="padding:24px;font-size:14px;line-height:1.55;">
      {content_html}
    </div>
    <div style="padding:14px 24px;background:#F8FAFC;border-top:1px solid #E2E8F0;font-size:12px;color:#64748B;">
      Automated notification from MarketFlow · Please do not reply directly to this message.
    </div>
  </div>
</body>
</html>"""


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
    subject = f"[MarketFlow] Job #{run_id} ({partner_code}) — {status}"
    body = f"Job #{run_id} for partner {partner_code} transitioned to {status}.\n\nDetails: {detail}"
    html_body = _wrap_html_email(
        f"Job #{run_id} · {status}",
        f"Partner: {partner_code}",
        f"<p style='margin:0 0 12px;'>Status transitioned to <strong>{html.escape(status)}</strong>.</p>"
        f"<div style='padding:12px 14px;background:#F8FAFC;border-left:4px solid #2563EB;border-radius:6px;font-size:13px;'>"
        f"{html.escape(detail)}</div>",
    )
    sent = False
    if to_email:
        sent = _dispatch_email(notifier, to_email, subject, body, html_body)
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
    seed_decoy_qa: dict[str, Any] | None = None,
    seed_decoy_pdf: bytes | None = None,
    stop_reason: str | None = None,
    backend: NotificationBackend | None = None,
) -> bool:
    """Send clean HTML + plain-text stage filtering & rejection report to Partner and DBM Team."""
    notifier = backend or get_notification_backend()
    subject = f"[MarketFlow] Job #{run_id} ({partner_code} / {campaign_code}) — {status}"

    lines = [
        f"MarketFlow Job Filtering Report — Job #{run_id}",
        f"Partner: {partner_code} | Campaign: {campaign_code} | Status: {status}",
        f"Summary: In={total_in} | Accepted={total_mailable} | Rejected={total_rejected}",
        "",
    ]
    if stop_reason:
        lines.append(f"ALERT / RETURN REASON: {stop_reason}")
        lines.append("")

    lines.append("Stage-by-Stage Breakdown:")
    stage_rows_html: list[str] = []
    for st in stage_breakdown:
        step_label = _STAGE_DISPLAY.get(st["step_name"], st["step_name"])
        reasons = st.get("reason_counts") or {}
        reason_text = (
            "; ".join(f"{k} ({v}): {explain_reason_code(k) or ''}" for k, v in reasons.items())
            if reasons
            else "None"
        )
        lines.append(
            f"  - {step_label}: in={st['in_count']}, passed={st['passed_count']}, "
            f"rejected={st['rejected_count']} [{st['tolerance_status']}] | {reason_text}"
        )
        tol = str(st.get("tolerance_status", "PASS"))
        tol_bg = "#DCFCE7" if tol == "PASS" else ("#FEF3C7" if tol == "WARNING" else "#FEE2E2")
        tol_fg = "#166534" if tol == "PASS" else ("#92400E" if tol == "WARNING" else "#991B1B")
        reason_html = (
            "<br>".join(
                f"<strong>{html.escape(str(k))} ({v}):</strong> {html.escape(explain_reason_code(str(k)) or '')}"
                for k, v in reasons.items()
            )
            if reasons
            else "<span style='color:#64748B;'>—</span>"
        )
        stage_rows_html.append(
            f"<tr>"
            f"<td style='padding:8px 10px;border-bottom:1px solid #E2E8F0;font-weight:600;'>{html.escape(step_label)}</td>"
            f"<td style='padding:8px 10px;border-bottom:1px solid #E2E8F0;text-align:right;'>{st['in_count']}</td>"
            f"<td style='padding:8px 10px;border-bottom:1px solid #E2E8F0;text-align:right;color:#15803D;font-weight:600;'>{st['passed_count']}</td>"
            f"<td style='padding:8px 10px;border-bottom:1px solid #E2E8F0;text-align:right;color:#B91C1C;font-weight:600;'>{st['rejected_count']}</td>"
            f"<td style='padding:8px 10px;border-bottom:1px solid #E2E8F0;'><span style='padding:2px 8px;border-radius:999px;font-size:11px;font-weight:600;background:{tol_bg};color:{tol_fg};'>{html.escape(tol)}</span></td>"
            f"<td style='padding:8px 10px;border-bottom:1px solid #E2E8F0;font-size:12px;'>{reason_html}</td>"
            f"</tr>"
        )

    ai_html = ""
    if ai_summary:
        likely = ai_summary.get("likely_converters", 0)
        evaluated = ai_summary.get("evaluated_mailable_count", 0)
        rate = ai_summary.get("predicted_conversion_rate_pct", 0)
        lines.extend(
            [
                "",
                "AI Conversion Propensity Forecast:",
                f"  - Likely Converters: {likely} / {evaluated} (Predicted Rate: {rate}%)",
                f"  - Tiers: HIGH={ai_summary.get('high_tier_count', 0)}, "
                f"MEDIUM={ai_summary.get('medium_tier_count', 0)}, LOW={ai_summary.get('low_tier_count', 0)}",
            ]
        )
        ai_html = (
            f"<div style='margin-top:18px;padding:12px 14px;background:#F8FAFC;border:1px solid #E2E8F0;border-radius:8px;font-size:13px;'>"
            f"<strong>AI Conversion Propensity Forecast:</strong> {likely} / {evaluated} likely converters "
            f"(<strong>{rate}%</strong> avg) · HIGH {ai_summary.get('high_tier_count', 0)} · "
            f"MEDIUM {ai_summary.get('medium_tier_count', 0)} · LOW {ai_summary.get('low_tier_count', 0)}"
            f"</div>"
        )

    qa_html = ""
    if seed_decoy_qa:
        lines.extend(
            [
                "",
                "Seed & Decoy QA Quality Comparison (Acxiom & Pipeline Audit):",
                f"  - Mailable Ratio: {seed_decoy_qa.get('mailable_pct', 0)}% | Drop Ratio: {seed_decoy_qa.get('drop_pct', 0)}%",
                f"  - Seed/Decoy Evaluated: {seed_decoy_qa.get('seed_count', 0)} (Pass Rate: {seed_decoy_qa.get('seed_pass_rate_pct', 100.0)}%)",
                f"  - Acxiom Hygiene Accuracy: {seed_decoy_qa.get('hygiene_accuracy_pct', 100.0)}% | Grade: {seed_decoy_qa.get('quality_grade', 'EXCELLENT')}",
            ]
        )
        qa_html = (
            f"<div style='margin-top:14px;padding:12px 14px;background:#EFF6FF;border:1px solid #BFDBFE;border-radius:8px;font-size:13px;'>"
            f"<strong>Seed &amp; Decoy QA Quality Report (Acxiom Comparison):</strong> "
            f"Mailable <strong>{seed_decoy_qa.get('mailable_pct', 0)}%</strong> · "
            f"Filtered <strong>{seed_decoy_qa.get('drop_pct', 0)}%</strong> · "
            f"Seed Pass Rate <strong>{seed_decoy_qa.get('seed_pass_rate_pct', 100.0)}%</strong> "
            f"({seed_decoy_qa.get('seed_count', 0)} seeds) · "
            f"Grade: <strong>{html.escape(str(seed_decoy_qa.get('quality_grade', 'EXCELLENT')))}</strong>"
            f"</div>"
        )

    alert_html = ""
    if stop_reason:
        alert_html = (
            f"<div style='margin-bottom:16px;padding:12px 14px;background:#FEF2F2;border-left:4px solid #DC2626;"
            f"border-radius:6px;color:#991B1B;font-size:13px;'><strong>Action Required:</strong> {html.escape(stop_reason)}</div>"
        )

    content_html = f"""
      {alert_html}
      <div style="display:flex;gap:12px;margin-bottom:18px;">
        <div style="flex:1;padding:12px;background:#F8FAFC;border:1px solid #E2E8F0;border-radius:8px;text-align:center;">
          <div style="font-size:11px;color:#64748B;text-transform:uppercase;">Records In</div>
          <div style="font-size:20px;font-weight:700;">{total_in}</div>
        </div>
        <div style="flex:1;padding:12px;background:#F0FDF4;border:1px solid #BBF7D0;border-radius:8px;text-align:center;">
          <div style="font-size:11px;color:#166534;text-transform:uppercase;">Accepted (Mailable)</div>
          <div style="font-size:20px;font-weight:700;color:#15803D;">{total_mailable}</div>
        </div>
        <div style="flex:1;padding:12px;background:#FEF2F2;border:1px solid #FECACA;border-radius:8px;text-align:center;">
          <div style="font-size:11px;color:#991B1B;text-transform:uppercase;">Rejected</div>
          <div style="font-size:20px;font-weight:700;color:#B91C1C;">{total_rejected}</div>
        </div>
      </div>
      <table style="width:100%;border-collapse:collapse;font-size:13px;">
        <thead>
          <tr style="background:#F8FAFC;text-align:left;">
            <th style="padding:8px 10px;border-bottom:2px solid #CBD5E1;">Stage</th>
            <th style="padding:8px 10px;border-bottom:2px solid #CBD5E1;text-align:right;">In</th>
            <th style="padding:8px 10px;border-bottom:2px solid #CBD5E1;text-align:right;">Pass</th>
            <th style="padding:8px 10px;border-bottom:2px solid #CBD5E1;text-align:right;">Drop</th>
            <th style="padding:8px 10px;border-bottom:2px solid #CBD5E1;">Status</th>
            <th style="padding:8px 10px;border-bottom:2px solid #CBD5E1;">Rejection Reasons</th>
          </tr>
        </thead>
        <tbody>
          {''.join(stage_rows_html)}
        </tbody>
      </table>
      {ai_html}
      {qa_html}
    """

    html_body = _wrap_html_email(
        f"Job #{run_id} · {status}",
        f"Partner: {partner_code} · Campaign: {campaign_code}",
        content_html,
    )
    body = "\n".join(lines)
    attachments = [(f"seed_decoy_qa_job_{run_id}.pdf", seed_decoy_pdf)] if seed_decoy_pdf else None
    any_sent = False
    for recipient in {e for e in (partner_email, dbm_email) if e}:
        if _dispatch_email(notifier, recipient, subject, body, html_body, attachments=attachments):
            any_sent = True
    notifier.send_teams(subject, body)
    return any_sent
