from __future__ import annotations

import asyncio
import html
import smtplib
import ssl
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from email.utils import formataddr

from app.config import Settings

CST = timezone(timedelta(hours=8))


def _format_time(ts: float | None = None) -> str:
    dt = datetime.fromtimestamp(ts, tz=CST) if ts else datetime.now(tz=CST)
    return dt.strftime("%Y-%m-%d %H:%M:%S CST")


def render_alert_email(
    *,
    site_name: str,
    ops_url: str,
    severity: str,
    title: str,
    summary: str,
    details: list[tuple[str, str]],
) -> tuple[str, str, str]:
    badge_map = {
        "critical": ("CRITICAL", "#dc2626", "#fef2f2"),
        "warning": ("WARNING", "#d97706", "#fffbeb"),
        "resolved": ("RESOLVED", "#16a34a", "#f0fdf4"),
        "info": ("INFO", "#2563eb", "#eff6ff"),
    }
    label, fg, bg = badge_map.get(severity.lower(), ("INFO", "#2563eb", "#eff6ff"))
    subject = f"[{label}] {title} — {site_name}"

    lines = [
        f"{site_name} · Automated Alert",
        f"级别: {label}",
        f"标题: {title}",
        "",
        summary,
        "",
    ]
    for k, v in details:
        lines.append(f"- {k}: {v}")
    lines.extend(["", f"运维控制台: {ops_url}", f"时间: {_format_time()}"])
    text_body = "\n".join(lines)

    rows_html = "".join(
        f"<tr><td style='padding:8px 12px;color:#6b7280;font-size:13px;border-bottom:1px solid #f1f5f9;white-space:nowrap'>{html.escape(k)}</td>"
        f"<td style='padding:8px 12px;color:#111114;font-size:13px;font-family:ui-monospace,Consolas,monospace;border-bottom:1px solid #f1f5f9'>{html.escape(v)}</td></tr>"
        for k, v in details
    )
    html_body = f"""<div style="font-family:-apple-system,'PingFang SC','Microsoft YaHei',sans-serif;max-width:540px;margin:24px auto;padding:28px;background:#ffffff;border:1px solid #e5e7eb;border-radius:16px;color:#111114">
  <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:18px">
    <span style="font-size:11px;letter-spacing:.16em;text-transform:uppercase;color:#6b7280;font-weight:600">{html.escape(site_name)}</span>
    <span style="display:inline-block;padding:4px 10px;border-radius:999px;font-size:11px;font-weight:700;letter-spacing:.08em;color:{fg};background:{bg}">{label}</span>
  </div>
  <h1 style="font-size:20px;line-height:1.35;margin:0 0 10px;color:#111114">{html.escape(title)}</h1>
  <p style="font-size:14px;line-height:1.6;color:#4b5563;margin:0 0 20px">{html.escape(summary)}</p>
  <table style="width:100%;border-collapse:collapse;background:#fafafa;border-radius:10px;overflow:hidden;margin-bottom:22px">
    {rows_html}
  </table>
  <a href="{html.escape(ops_url)}" style="display:inline-block;padding:10px 18px;background:#111114;color:#ffffff;text-decoration:none;border-radius:10px;font-size:13px;font-weight:500">打开 CopyLee Ops 控制台</a>
  <p style="margin:22px 0 0;font-size:12px;color:#9ca3af">{html.escape(site_name)} · Automated Alert · {_format_time()}</p>
</div>"""
    return subject, text_body, html_body


def send_smtp_sync(settings: Settings, subject: str, text_body: str, html_body: str, recipients: list[str] | None = None) -> None:
    to_list = recipients or settings.recipients
    if not to_list:
        raise ValueError("No alert recipient email configured")
    if not (settings.smtp_host and settings.smtp_username and settings.smtp_password):
        raise ValueError("SMTP credentials not configured")

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["Reply-To"] = "support@copylee.cn"
    msg["From"] = formataddr((settings.smtp_from_name, settings.smtp_from_address or settings.smtp_username))
    msg["To"] = ", ".join(to_list)
    msg.set_content(text_body)
    msg.add_alternative(html_body, subtype="html")

    context = ssl.create_default_context()
    sec = settings.smtp_security.lower()
    if sec == "ssl":
        client = smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port, context=context, timeout=20)
    else:
        client = smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=20)
    with client:
        if sec == "starttls":
            client.starttls(context=context)
        client.login(settings.smtp_username, settings.smtp_password)
        client.send_message(msg)


async def send_alert_email(
    settings: Settings,
    *,
    severity: str,
    title: str,
    summary: str,
    details: list[tuple[str, str]],
    recipients: list[str] | None = None,
) -> tuple[str, str, str]:
    """Returns (subject, delivery_status, error_message)."""
    subject, text_body, html_body = render_alert_email(
        site_name=settings.site_name,
        ops_url=settings.ops_url,
        severity=severity,
        title=title,
        summary=summary,
        details=details,
    )
    to_list = recipients if recipients is not None else settings.recipients
    if not (settings.smtp_host and settings.smtp_username and settings.smtp_password and to_list):
        return subject, "skipped", "SMTP or recipients not configured"
    try:
        await asyncio.to_thread(send_smtp_sync, settings, subject, text_body, html_body, to_list)
        return subject, "sent", ""
    except Exception as exc:
        return subject, "failed", str(exc)[:300]
