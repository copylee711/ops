from __future__ import annotations

import json
import re
import time
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx
from fastapi import APIRouter, HTTPException, Query, Request, Response
from pydantic import BaseModel, Field

from app.alerts.mailer import send_alert_email
from app.auth import clear_session, get_session, login_local, require_admin, try_homepage_bridge
from app.config import MonitorConfig, Settings
from app.database import Database
from app.exporter import (
    _summarize_checks,
    build_export_snapshot,
    compute_reliability_stats,
    render_markdown_report,
)
from app.monitors.probes import run_probe
from app.routes.public import build_90_day_bars

router = APIRouter(prefix="/api/ops", tags=["ops"])


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=120)
    password: str = Field(min_length=1, max_length=256)


class MaintenanceRequest(BaseModel):
    enabled: bool
    duration_minutes: int = Field(default=60, ge=1, le=10080)
    note: str = Field(default="", max_length=300)


class CreateIncidentRequest(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    message: str = Field(default="", max_length=2000)
    severity: str = Field(default="minor")  # critical | major | minor | maintenance
    status: str = Field(default="investigating")  # investigating | identified | monitoring | scheduled | resolved
    monitor_id: str = ""
    is_public: bool = True


class UpdateIncidentRequest(BaseModel):
    status: str = Field(min_length=1, max_length=40)
    message: str | None = Field(default=None, max_length=2000)


class TestEmailRequest(BaseModel):
    recipient: str | None = None


class UpdateRecipientsRequest(BaseModel):
    recipients: list[str] = Field(min_length=1, max_length=20)


EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]{1,64}@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+$")


def get_effective_recipients(db: Database, settings: Settings) -> list[str]:
    saved = db.get_setting("alert_recipients")
    if isinstance(saved, list):
        return [str(e).strip() for e in saved if str(e).strip()]
    return settings.recipients


@router.get("/auth/me")
async def auth_me(request: Request, response: Response) -> dict[str, Any]:
    db: Database = request.app.state.db
    settings: Settings = request.app.state.settings
    sess = get_session(request, db)
    if sess:
        return {
            "authenticated": True,
            "username": sess["username"],
            "authSource": sess["auth_source"],
            "csrfToken": sess["csrf_token"],
        }
    bridged = await try_homepage_bridge(request, db, settings, response)
    if bridged:
        return {"authenticated": True, **bridged}
    return {
        "authenticated": False,
        "homepageBridgeEnabled": settings.homepage_bridge_enabled,
    }


@router.post("/auth/login")
async def auth_login(body: LoginRequest, request: Request, response: Response) -> dict[str, Any]:
    db: Database = request.app.state.db
    settings: Settings = request.app.state.settings
    info = login_local(db, settings, request, response, body.username, body.password)
    return {"authenticated": True, **info}


@router.post("/auth/logout")
async def auth_logout(request: Request, response: Response) -> dict[str, Any]:
    db: Database = request.app.state.db
    clear_session(db, request, response)
    return {"ok": True}


@router.get("/overview")
async def ops_overview(request: Request) -> dict[str, Any]:
    require_admin(request, write=False)
    db: Database = request.app.state.db
    cfg: MonitorConfig = request.app.state.monitor_config
    settings: Settings = request.app.state.settings
    now = time.time()
    checks_24h = db.get_checks_range(now - 86400, now, only_anomalies=False, limit=10000)
    stats_24h = _summarize_checks(checks_24h)

    monitors_out = []
    certs_out = []
    for spec in cfg.monitors:
        state = db.get_monitor_state(spec.id)
        bars, uptime_90d = build_90_day_bars(db, spec.id, days=30)
        recent = db.get_recent_checks(spec.id, limit=40)
        in_maint = bool(state.get("maintenance_until") and float(state["maintenance_until"]) > now)
        m24 = stats_24h.get(spec.id, {})
        monitors_out.append(
            {
                "id": spec.id,
                "name": spec.name,
                "group": spec.group,
                "description": spec.description,
                "type": spec.type,
                "target": spec.target,
                "displayUrl": spec.display_url,
                "public": spec.public,
                "hostId": spec.host_id,
                "isTunnel": spec.is_tunnel,
                "dependsOn": spec.depends_on,
                "dependsOnHosts": spec.depends_on_hosts or [spec.host_id],
                "status": "maintenance" if in_maint else state["status"],
                "consecutiveFailures": state["consecutive_failures"],
                "lastCheckedAt": state["last_checked_at"],
                "lastLatencyMs": state["last_latency_ms"],
                "lastStatusCode": state["last_status_code"],
                "lastError": state["last_error"],
                "maintenanceUntil": state["maintenance_until"] if in_maint else None,
                "maintenanceNote": state["maintenance_note"] if in_maint else "",
                "uptime30d": uptime_90d,
                "stats24h": {
                    "uptimePercent": m24.get("uptimePercent"),
                    "p50Ms": m24.get("latencyP50Ms"),
                    "p95Ms": m24.get("latencyP95Ms"),
                    "p99Ms": m24.get("latencyP99Ms"),
                    "avgMs": m24.get("latencyAvgMs"),
                    "failedChecks": m24.get("failedChecks", 0),
                },
                "days": bars,
                "recent": recent,
            }
        )
        if spec.check_tls:
            certs_out.append(
                {
                    "monitorId": spec.id,
                    "name": spec.name,
                    "url": spec.display_url or spec.target,
                    "expiresAt": state.get("cert_expires_at"),
                    "daysLeft": state.get("cert_days_left"),
                    "issuer": state.get("cert_issuer", ""),
                    "subject": state.get("cert_subject", ""),
                }
            )

    hosts_out = []
    for host in cfg.hosts:
        latest = db.get_latest_host_metrics(host.id)
        history = db.get_host_history(host.id, limit=40)
        online = False
        age_sec = None
        if latest:
            age_sec = round(now - float(latest["recorded_at"]), 1)
            online = age_sec <= settings.host_offline_seconds
        tunnel_state = None
        if host.tunnel_monitor_id:
            ts = db.get_monitor_state(host.tunnel_monitor_id)
            tunnel_state = {
                "monitorId": host.tunnel_monitor_id,
                "status": ts["status"],
                "latencyMs": ts["last_latency_ms"],
                "lastCheckedAt": ts["last_checked_at"],
                "lastError": ts["last_error"],
            }
        hosts_out.append(
            {
                "id": host.id,
                "name": host.name,
                "role": host.role,
                "region": host.region,
                "mode": host.mode,
                "specs": host.specs,
                "online": online,
                "heartbeatAgeSec": age_sec,
                "metrics": latest,
                "history": history,
                "tunnel": tunnel_state,
            }
        )

    incidents = db.list_incidents(public_only=False, limit=40)
    alerts = db.list_alert_events(limit=50)
    effective_recipients = get_effective_recipients(db, settings)
    smtp_ready = bool(
        settings.smtp_host and settings.smtp_username and settings.smtp_password and effective_recipients
    )

    return {
        "updatedAt": now,
        "siteName": settings.site_name,
        "statusUrl": settings.status_url,
        "monitors": monitors_out,
        "hosts": hosts_out,
        "certificates": certs_out,
        "incidents": incidents,
        "alerts": alerts,
        "reliability30d": compute_reliability_stats(db, days=30),
        "alertConfig": {
            "smtpConfigured": smtp_ready,
            "smtpHost": settings.smtp_host,
            "smtpPort": settings.smtp_port,
            "smtpSecurity": settings.smtp_security,
            "smtpFrom": settings.smtp_from_address or settings.smtp_username,
            "recipients": effective_recipients,
            "cpuThreshold": settings.cpu_alert_threshold,
            "memoryThreshold": settings.memory_alert_threshold,
            "diskThreshold": settings.disk_alert_threshold,
            "certWarnDays": settings.cert_warn_days,
        },
    }


@router.post("/monitors/{monitor_id}/check")
async def trigger_monitor_check(monitor_id: str, request: Request) -> dict[str, Any]:
    require_admin(request, write=True)
    cfg: MonitorConfig = request.app.state.monitor_config
    runner = request.app.state.runner
    spec = next((m for m in cfg.monitors if m.id == monitor_id), None)
    if not spec:
        raise HTTPException(404, "Monitor not found")
    async with httpx.AsyncClient(verify=True) as client:
        outcome = await run_probe(spec, client)
    state = await runner.engine.process_monitor_probe(spec, outcome)
    return {"ok": outcome.ok, "latencyMs": outcome.latency_ms, "status": state["status"], "error": outcome.error}


@router.post("/monitors/{monitor_id}/maintenance")
async def set_maintenance(monitor_id: str, body: MaintenanceRequest, request: Request) -> dict[str, Any]:
    require_admin(request, write=True)
    db: Database = request.app.state.db
    cfg: MonitorConfig = request.app.state.monitor_config
    if not any(m.id == monitor_id for m in cfg.monitors):
        raise HTTPException(404, "Monitor not found")
    state = db.get_monitor_state(monitor_id)
    if body.enabled:
        state["maintenance_until"] = time.time() + body.duration_minutes * 60
        state["maintenance_note"] = body.note or "Scheduled maintenance"
        state["status"] = "maintenance"
    else:
        state["maintenance_until"] = None
        state["maintenance_note"] = ""
        if state["status"] == "maintenance":
            state["status"] = "operational"
    db.upsert_monitor_state(state)
    return {"ok": True, "maintenanceUntil": state["maintenance_until"]}


@router.post("/incidents")
async def create_incident(body: CreateIncidentRequest, request: Request) -> dict[str, Any]:
    require_admin(request, write=True)
    db: Database = request.app.state.db
    inc_id = db.create_incident(
        title=body.title,
        message=body.message,
        severity=body.severity,
        status=body.status,
        monitor_id=body.monitor_id,
        is_public=body.is_public,
        is_auto=False,
    )
    return {"ok": True, "id": inc_id}


@router.patch("/incidents/{incident_id}")
async def update_incident(incident_id: int, body: UpdateIncidentRequest, request: Request) -> dict[str, Any]:
    require_admin(request, write=True)
    db: Database = request.app.state.db
    if not db.update_incident(incident_id, body.status, body.message):
        raise HTTPException(404, "Incident not found")
    return {"ok": True}


@router.put("/alerts/recipients")
async def update_alert_recipients(body: UpdateRecipientsRequest, request: Request) -> dict[str, Any]:
    require_admin(request, write=True)
    db: Database = request.app.state.db

    cleaned: list[str] = []
    seen: set[str] = set()
    for raw in body.recipients:
        email = raw.strip()
        if not email:
            continue
        if not EMAIL_RE.match(email):
            raise HTTPException(422, f"邮箱格式无效：{email}")
        key = email.lower()
        if key not in seen:
            seen.add(key)
            cleaned.append(email)

    if not cleaned:
        raise HTTPException(422, "至少保留一个收件邮箱")

    db.set_setting("alert_recipients", cleaned)
    return {"ok": True, "recipients": cleaned}


@router.post("/alerts/test")
async def send_test_alert(body: TestEmailRequest, request: Request) -> dict[str, Any]:
    require_admin(request, write=True)
    db: Database = request.app.state.db
    settings: Settings = request.app.state.settings
    recipients = (
        [body.recipient.strip()]
        if body.recipient and body.recipient.strip()
        else get_effective_recipients(db, settings)
    )
    subject, status, err = await send_alert_email(
        settings,
        severity="info",
        title="CopyLee Ops 邮件告警测试",
        summary="这是一封来自 CopyLee Ops 独立告警通道的测试邮件。收到此邮件说明 SMTP 配置正常。",
        details=[
            ("发送节点", settings.local_host_id),
            ("SMTP 服务器", f"{settings.smtp_host}:{settings.smtp_port} ({settings.smtp_security})"),
            ("运维台地址", settings.ops_url),
        ],
        recipients=recipients,
    )
    db.record_alert_event(
        target_type="system",
        target_id="smtp-test",
        severity="info",
        event_type="test",
        subject=subject,
        body="Manual test alert email",
        delivery_status=status,
        delivery_error=err,
    )
    if status != "sent":
        raise HTTPException(502, f"邮件发送失败：{err}")
    return {"ok": True, "subject": subject}


@router.get("/export")
async def export_ops_state(
    request: Request,
    scope: str = Query(default="current", pattern="^(current|recent|anomalies)$"),
    hours: int = Query(default=24, ge=1, le=168),
    format: str = Query(default="json", pattern="^(json|markdown)$"),
    incident_id: int | None = Query(default=None, ge=1),
) -> Response:
    require_admin(request, write=False)
    db: Database = request.app.state.db
    cfg: MonitorConfig = request.app.state.monitor_config
    settings: Settings = request.app.state.settings

    try:
        snapshot = build_export_snapshot(
            db, cfg, settings, scope=scope, hours=hours, incident_id=incident_id
        )
    except KeyError as exc:
        raise HTTPException(404, str(exc)) from exc

    stamp = datetime.now(timezone(timedelta(hours=8))).strftime("%Y%m%d-%H%M%S")
    tag = f"incident-{incident_id}" if incident_id else (scope if scope == "current" else f"{scope}-{hours}h")

    if format == "markdown":
        content = render_markdown_report(snapshot)
        filename = f"copylee-ops-{tag}-{stamp}.md"
        return Response(
            content=content,
            media_type="text/markdown; charset=utf-8",
            headers={
                "Content-Disposition": f'attachment; filename="{filename}"',
                "Cache-Control": "no-store",
            },
        )

    content = json.dumps(snapshot, ensure_ascii=False, indent=2)
    filename = f"copylee-ops-{tag}-{stamp}.json"
    return Response(
        content=content,
        media_type="application/json; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-store",
        },
    )
