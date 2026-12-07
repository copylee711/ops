from __future__ import annotations

import time
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import APIRouter, Request

from app.config import MonitorConfig, MonitorSpec
from app.database import Database

router = APIRouter(prefix="/api/status", tags=["status"])


def build_90_day_bars(db: Database, monitor_id: str, days: int = 90) -> tuple[list[dict[str, Any]], float | None]:
    stats = db.get_daily_stats(monitor_id, days=days)
    today = datetime.now(UTC).date()
    bars: list[dict[str, Any]] = []
    total_all = 0
    ok_all = 0
    for offset in range(days - 1, -1, -1):
        d = (today - timedelta(days=offset)).strftime("%Y-%m-%d")
        row = stats.get(d)
        if not row or row["total_checks"] == 0:
            bars.append({"day": d, "status": "no_data", "uptime": None, "total": 0, "avgLatencyMs": None})
        else:
            t = int(row["total_checks"])
            ok = int(row["ok_checks"])
            total_all += t
            ok_all += ok
            pct = round((ok / t) * 100.0, 2)
            avg_lat = (
                round(float(row["latency_sum_ms"]) / int(row["latency_count"]), 1)
                if row["latency_count"]
                else None
            )
            st = "operational" if pct >= 99.5 else ("degraded" if pct >= 95.0 else "outage")
            bars.append({"day": d, "status": st, "uptime": pct, "total": t, "avgLatencyMs": avg_lat})
    overall = round((ok_all / total_all) * 100.0, 2) if total_all > 0 else None
    return bars, overall


def _public_monitor_status(state: dict[str, Any], now: float) -> str:
    if state.get("maintenance_until") and float(state["maintenance_until"]) > now:
        return "maintenance"
    st = state.get("status", "unknown")
    if st == "suspected":
        return "degraded"
    return st


def serialize_public_monitor(db: Database, spec: MonitorSpec, now: float) -> dict[str, Any]:
    state = db.get_monitor_state(spec.id)
    bars, uptime_90d = build_90_day_bars(db, spec.id, days=90)
    recent = db.get_recent_checks(spec.id, limit=30)
    latencies = [r["latency_ms"] for r in recent if r["latency_ms"] is not None]
    avg_recent = round(sum(latencies) / len(latencies), 1) if latencies else None
    return {
        "id": spec.id,
        "name": spec.name,
        "group": spec.group,
        "description": spec.description,
        "url": spec.display_url,
        "status": _public_monitor_status(state, now),
        "uptime90d": uptime_90d,
        "latencyMs": state.get("last_latency_ms"),
        "avgLatencyMs": avg_recent,
        "lastCheckedAt": state.get("last_checked_at"),
        "maintenanceNote": state.get("maintenance_note") if _public_monitor_status(state, now) == "maintenance" else "",
        "days": bars,
    }


@router.get("/summary")
async def public_status_summary(request: Request) -> dict[str, Any]:
    db: Database = request.app.state.db
    cfg: MonitorConfig = request.app.state.monitor_config
    settings = request.app.state.settings
    now = time.time()

    public_specs = [m for m in cfg.monitors if m.public]
    services = [serialize_public_monitor(db, m, now) for m in public_specs]

    statuses = [s["status"] for s in services]
    if any(st == "outage" for st in statuses):
        overall = "outage"
    elif any(st == "degraded" for st in statuses):
        overall = "degraded"
    elif any(st == "maintenance" for st in statuses):
        overall = "maintenance"
    elif services and all(st == "operational" for st in statuses):
        overall = "operational"
    else:
        overall = "unknown"

    incidents = [
        {
            "id": inc["id"],
            "title": inc["title"],
            "status": inc["status"],
            "severity": inc["severity"],
            "message": inc["message"],
            "startedAt": inc["started_at"],
            "resolvedAt": inc["resolved_at"],
            "updatedAt": inc["updated_at"],
        }
        for inc in db.list_incidents(public_only=True, limit=20)
    ]

    return {
        "siteName": settings.site_name,
        "overall": overall,
        "updatedAt": now,
        "services": services,
        "incidents": incidents,
    }
