from __future__ import annotations

import math
import time
from datetime import datetime, timedelta, timezone
from typing import Any

from app.config import MonitorConfig, Settings
from app.database import Database

CST = timezone(timedelta(hours=8))


def _iso_cst(ts: float | None) -> str | None:
    if ts is None:
        return None
    return datetime.fromtimestamp(ts, tz=CST).strftime("%Y-%m-%d %H:%M:%S CST")


def _percentile(sorted_vals: list[float], p: float) -> float | None:
    if not sorted_vals:
        return None
    idx = min(len(sorted_vals) - 1, max(0, math.ceil((p / 100.0) * len(sorted_vals)) - 1))
    return round(sorted_vals[idx], 1)


def _summarize_checks(checks: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    grouped: dict[str, list[dict[str, Any]]] = {}
    for c in checks:
        grouped.setdefault(c["monitor_id"], []).append(c)

    out: dict[str, dict[str, Any]] = {}
    for mid, items in grouped.items():
        total = len(items)
        ok_cnt = sum(1 for x in items if x["ok"])
        lats = sorted(float(x["latency_ms"]) for x in items if x["latency_ms"] is not None)
        errors = [
            {
                "time": _iso_cst(x["checked_at"]),
                "statusCode": x["status_code"],
                "latencyMs": x["latency_ms"],
                "error": x["error"],
            }
            for x in items
            if not x["ok"]
        ][-20:]
        out[mid] = {
            "totalChecks": total,
            "okChecks": ok_cnt,
            "failedChecks": total - ok_cnt,
            "uptimePercent": round((ok_cnt / total) * 100.0, 2) if total else None,
            "latencyMinMs": round(lats[0], 1) if lats else None,
            "latencyP50Ms": _percentile(lats, 50),
            "latencyAvgMs": round(sum(lats) / len(lats), 1) if lats else None,
            "latencyP95Ms": _percentile(lats, 95),
            "latencyP99Ms": _percentile(lats, 99),
            "latencyMaxMs": round(lats[-1], 1) if lats else None,
            "recentFailures": errors,
        }
    return out


def compute_reliability_stats(db: Database, days: int = 30) -> dict[str, Any]:
    now = time.time()
    since = now - days * 86400
    incidents = db.list_incidents_range(since, now, limit=500)
    auto_incidents = [i for i in incidents if i.get("is_auto")]
    resolved_durations = [
        max(0.0, float(i["resolved_at"]) - float(i["started_at"]))
        for i in auto_incidents
        if i.get("resolved_at")
    ]
    mttr_sec = round(sum(resolved_durations) / len(resolved_durations), 1) if resolved_durations else None
    total_downtime_sec = round(sum(resolved_durations), 1)
    return {
        "windowDays": days,
        "outageCount": len(auto_incidents),
        "resolvedCount": len(resolved_durations),
        "mttrSeconds": mttr_sec,
        "totalDowntimeSeconds": total_downtime_sec,
    }


def _summarize_hosts(metrics: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    grouped: dict[str, list[dict[str, Any]]] = {}
    for m in metrics:
        grouped.setdefault(m["host_id"], []).append(m)

    out: dict[str, dict[str, Any]] = {}
    for hid, items in grouped.items():
        cpus = [float(x["cpu_percent"]) for x in items]
        mems = [float(x["memory_percent"]) for x in items]
        disks = [float(x["disk_percent"]) for x in items]
        loads = [float(x["load_1m"]) for x in items]
        out[hid] = {
            "samples": len(items),
            "cpuAvg": round(sum(cpus) / len(cpus), 1),
            "cpuMax": round(max(cpus), 1),
            "memoryAvg": round(sum(mems) / len(mems), 1),
            "memoryMax": round(max(mems), 1),
            "diskMax": round(max(disks), 1),
            "load1mMax": round(max(loads), 2),
        }
    return out


def build_export_snapshot(
    db: Database,
    cfg: MonitorConfig,
    settings: Settings,
    *,
    scope: str = "current",
    hours: int = 24,
    incident_id: int | None = None,
) -> dict[str, Any]:
    now = time.time()
    target_incident: dict[str, Any] | None = None

    if incident_id is not None:
        target_incident = db.get_incident(incident_id)
        if not target_incident:
            raise KeyError(f"Incident {incident_id} not found")
        scope = "incident"
        since_ts = float(target_incident["started_at"]) - 15 * 60
        end_base = float(target_incident["resolved_at"]) if target_incident["resolved_at"] else now
        until_ts = min(now, end_base + 15 * 60)
    elif scope == "current":
        since_ts = now - 3600
        until_ts = now
    elif scope == "anomalies":
        hours = max(1, min(hours, 168))
        since_ts = now - hours * 3600
        until_ts = now
    else:
        scope = "recent"
        hours = max(1, min(hours, 168))
        since_ts = now - hours * 3600
        until_ts = now

    # Current snapshot of monitors & certs
    monitors_now = []
    certs_now = []
    for spec in cfg.monitors:
        st = db.get_monitor_state(spec.id)
        monitors_now.append(
            {
                "id": spec.id,
                "name": spec.name,
                "group": spec.group,
                "type": spec.type,
                "target": spec.target,
                "hostId": spec.host_id,
                "public": spec.public,
                "isTunnel": spec.is_tunnel,
                "dependsOn": spec.depends_on,
                "dependsOnHosts": spec.depends_on_hosts or [spec.host_id],
                "status": st["status"],
                "consecutiveFailures": st["consecutive_failures"],
                "lastCheckedAt": _iso_cst(st["last_checked_at"]),
                "lastLatencyMs": st["last_latency_ms"],
                "lastStatusCode": st["last_status_code"],
                "lastError": st["last_error"],
            }
        )
        if spec.check_tls:
            certs_now.append(
                {
                    "monitorId": spec.id,
                    "name": spec.name,
                    "subject": st.get("cert_subject", ""),
                    "issuer": st.get("cert_issuer", ""),
                    "expiresAt": _iso_cst(st.get("cert_expires_at")),
                    "daysLeft": st.get("cert_days_left"),
                }
            )

    hosts_now = []
    for h in cfg.hosts:
        latest = db.get_latest_host_metrics(h.id)
        age = round(now - float(latest["recorded_at"]), 1) if latest else None
        hosts_now.append(
            {
                "id": h.id,
                "name": h.name,
                "role": h.role,
                "specs": h.specs,
                "online": bool(age is not None and age <= settings.host_offline_seconds),
                "heartbeatAgeSec": age,
                "latest": {
                    **{k: v for k, v in latest.items() if k != "id"},
                    "recordedAt": _iso_cst(latest["recorded_at"]),
                }
                if latest
                else None,
            }
        )

    payload: dict[str, Any] = {
        "schemaVersion": "1.0",
        "siteName": settings.site_name,
        "exportedAt": _iso_cst(now),
        "scope": scope,
        "window": {
            "from": _iso_cst(since_ts),
            "to": _iso_cst(until_ts),
            "hours": round((until_ts - since_ts) / 3600.0, 2),
        },
        "currentMonitors": monitors_now,
        "certificates": certs_now,
        "currentHosts": hosts_now,
        "reliability30d": compute_reliability_stats(db, days=30),
    }

    if target_incident:
        payload["focusIncident"] = {
            **target_incident,
            "startedAtText": _iso_cst(target_incident["started_at"]),
            "resolvedAtText": _iso_cst(target_incident["resolved_at"]),
        }

    if scope == "current":
        payload["incidents"] = [
            {
                **inc,
                "startedAtText": _iso_cst(inc["started_at"]),
                "resolvedAtText": _iso_cst(inc["resolved_at"]),
            }
            for inc in db.list_incidents(public_only=False, limit=20)
        ]
        payload["alerts"] = [
            {**a, "createdAtText": _iso_cst(a["created_at"])}
            for a in db.list_alert_events(limit=30)
        ]
    elif scope == "anomalies":
        all_checks = db.get_checks_range(since_ts, until_ts, only_anomalies=False, limit=10000)
        anomaly_checks = db.get_checks_range(since_ts, until_ts, only_anomalies=True, limit=2000)
        anomaly_hosts = db.get_host_metrics_range(since_ts, until_ts, only_anomalies=True, limit=1500)
        incidents = db.list_incidents_range(since_ts, until_ts)
        alerts = db.list_alert_events_range(since_ts, until_ts)

        payload["windowStats"] = {
            "monitors": _summarize_checks(all_checks),
            "anomalyCheckCount": len(anomaly_checks),
            "anomalyHostSampleCount": len(anomaly_hosts),
            "incidentCount": len(incidents),
            "alertCount": len(alerts),
        }
        payload["anomalyChecks"] = [
            {**c, "checkedAtText": _iso_cst(c["checked_at"])} for c in anomaly_checks
        ]
        payload["anomalyHostSamples"] = [
            {**h, "recordedAtText": _iso_cst(h["recorded_at"])} for h in anomaly_hosts
        ]
        payload["incidents"] = [
            {
                **inc,
                "startedAtText": _iso_cst(inc["started_at"]),
                "resolvedAtText": _iso_cst(inc["resolved_at"]),
            }
            for inc in incidents
        ]
        payload["alerts"] = [
            {**a, "createdAtText": _iso_cst(a["created_at"])} for a in alerts
        ]
    else:
        # recent or incident diagnostic window
        checks = db.get_checks_range(since_ts, until_ts, only_anomalies=False, limit=5000)
        host_samples = db.get_host_metrics_range(since_ts, until_ts, only_anomalies=False, limit=3000)
        incidents = db.list_incidents_range(since_ts, until_ts)
        alerts = db.list_alert_events_range(since_ts, until_ts)

        payload["windowStats"] = {
            "monitors": _summarize_checks(checks),
            "hosts": _summarize_hosts(host_samples),
        }
        payload["checks"] = [{**c, "checkedAtText": _iso_cst(c["checked_at"])} for c in checks]
        payload["hostSamples"] = [
            {**h, "recordedAtText": _iso_cst(h["recorded_at"])} for h in host_samples
        ]
        payload["incidents"] = [
            {
                **inc,
                "startedAtText": _iso_cst(inc["started_at"]),
                "resolvedAtText": _iso_cst(inc["resolved_at"]),
            }
            for inc in incidents
        ]
        payload["alerts"] = [
            {**a, "createdAtText": _iso_cst(a["created_at"])} for a in alerts
        ]

    return payload


def render_markdown_report(snapshot: dict[str, Any]) -> str:
    lines: list[str] = [
        f"# {snapshot['siteName']} — Ops Diagnostic Snapshot",
        "",
        f"- **Exported At**: `{snapshot['exportedAt']}`",
        f"- **Scope**: `{snapshot['scope']}`",
        f"- **Window**: `{snapshot['window']['from']}` → `{snapshot['window']['to']}` ({snapshot['window']['hours']}h)",
        "",
    ]

    if snapshot.get("focusIncident"):
        inc = snapshot["focusIncident"]
        lines.extend(
            [
                "## Focus Incident",
                f"- **Title**: {inc['title']} (`{inc['severity']}` / `{inc['status']}`)",
                f"- **Started**: `{inc['startedAtText']}`",
                f"- **Resolved**: `{inc['resolvedAtText'] or 'Unresolved'}`",
                f"- **Details**: {inc['message'] or '—'}",
                "",
            ]
        )

    lines.extend(
        [
            "## Current Service Status",
            "| Service | Type | Node | Status | Latency | HTTP | Last Error |",
            "| --- | --- | --- | --- | --- | --- | --- |",
        ]
    )
    for m in snapshot.get("currentMonitors", []):
        lat = f"{m['lastLatencyMs']} ms" if m["lastLatencyMs"] is not None else "—"
        code = str(m["lastStatusCode"]) if m["lastStatusCode"] is not None else "—"
        err = (m["lastError"] or "—").replace("|", "\\|")
        lines.append(f"| {m['name']} (`{m['id']}`) | {m['type']} | {m['hostId']} | **{m['status']}** | {lat} | {code} | {err} |")
    lines.append("")

    if snapshot.get("certificates"):
        lines.extend(
            [
                "## HTTPS Certificates",
                "| Service | Subject | Issuer | Expires | Days Left |",
                "| --- | --- | --- | --- | --- |",
            ]
        )
        for c in snapshot["certificates"]:
            days = f"{c['daysLeft']}d" if c["daysLeft"] is not None else "—"
            lines.append(f"| {c['name']} | `{c['subject'] or '—'}` | {c['issuer'] or '—'} | {c['expiresAt'] or '—'} | {days} |")
        lines.append("")

    lines.extend(
        [
            "## Infrastructure Nodes",
            "| Node | Status | CPU | Memory | Disk (/) | Load (1/5/15m) | Containers |",
            "| --- | --- | --- | --- | --- | --- | --- |",
        ]
    )
    for h in snapshot.get("currentHosts", []):
        m = h.get("latest")
        if m:
            ctns = ", ".join(f"{c['name']}({c['state']})" for c in m.get("containers", [])) or "—"
            lines.append(
                f"| {h['name']} (`{h['id']}`) | {'online' if h['online'] else 'offline'} | "
                f"{m['cpu_percent']}% | {m['memory_percent']}% ({round(m['memory_used_mb'])}/{round(m['memory_total_mb'])}MB) | "
                f"{m['disk_percent']}% ({m['disk_used_gb']}/{m['disk_total_gb']}GB) | "
                f"{m['load_1m']}/{m['load_5m']}/{m['load_15m']} | {ctns} |"
            )
        else:
            lines.append(f"| {h['name']} (`{h['id']}`) | offline | — | — | — | — | — |")
    lines.append("")

    if snapshot.get("reliability30d"):
        rel = snapshot["reliability30d"]
        mttr_str = f"{round(rel['mttrSeconds'] / 60.0, 1)}m" if rel["mttrSeconds"] is not None else "—"
        lines.extend(
            [
                "## Reliability Summary (30d)",
                f"- **Auto Outages**: {rel['outageCount']} (resolved: {rel['resolvedCount']})",
                f"- **MTTR**: {mttr_str}",
                f"- **Total Recorded Downtime**: {round(rel['totalDowntimeSeconds'] / 60.0, 1)}m",
                "",
            ]
        )

    win_mon = (snapshot.get("windowStats") or {}).get("monitors")
    if win_mon:
        lines.extend(
            [
                "## Window Probe Summary",
                "| Monitor | Checks | Failed | Uptime | P50 | Avg | P95 | P99 | Max |",
                "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
            ]
        )
        for mid, st in win_mon.items():
            up = f"{st['uptimePercent']}%" if st["uptimePercent"] is not None else "—"
            p50 = f"{st.get('latencyP50Ms')}ms" if st.get("latencyP50Ms") is not None else "—"
            avg = f"{st['latencyAvgMs']}ms" if st["latencyAvgMs"] is not None else "—"
            p95 = f"{st['latencyP95Ms']}ms" if st["latencyP95Ms"] is not None else "—"
            p99 = f"{st.get('latencyP99Ms')}ms" if st.get("latencyP99Ms") is not None else "—"
            mx = f"{st['latencyMaxMs']}ms" if st["latencyMaxMs"] is not None else "—"
            lines.append(f"| `{mid}` | {st['totalChecks']} | {st['failedChecks']} | {up} | {p50} | {avg} | {p95} | {p99} | {mx} |")
        lines.append("")

    if snapshot.get("anomalyChecks"):
        lines.extend(
            [
                f"## Anomaly Probes ({len(snapshot['anomalyChecks'])})",
                "| Time | Monitor | OK | Status | Latency | Error |",
                "| --- | --- | --- | --- | --- | --- |",
            ]
        )
        for c in snapshot["anomalyChecks"][-100:]:
            err = (c.get("error") or "—").replace("|", "\\|")
            lines.append(
                f"| {c['checkedAtText']} | `{c['monitor_id']}` | {bool(c['ok'])} | "
                f"{c.get('status_code') or '—'} | {c.get('latency_ms') or '—'} ms | {err} |"
            )
        lines.append("")

    if snapshot.get("anomalyHostSamples"):
        lines.extend(
            [
                f"## Host Resource Anomalies ({len(snapshot['anomalyHostSamples'])})",
                "| Time | Node | CPU | Memory | Disk | Load 1m |",
                "| --- | --- | --- | --- | --- | --- |",
            ]
        )
        for hs in snapshot["anomalyHostSamples"][-80:]:
            lines.append(
                f"| {hs['recordedAtText']} | `{hs['host_id']}` | {hs['cpu_percent']}% | "
                f"{hs['memory_percent']}% | {hs['disk_percent']}% | {hs['load_1m']} |"
            )
        lines.append("")

    if snapshot.get("incidents"):
        lines.append("## Incidents")
        for inc in snapshot["incidents"]:
            lines.append(
                f"- **[{inc['status']}] {inc['title']}** (`{inc['severity']}`, started `{inc['startedAtText']}`, "
                f"resolved `{inc['resolvedAtText'] or '—'}`): {inc['message'] or '—'}"
            )
        lines.append("")

    if snapshot.get("alerts"):
        lines.extend(
            [
                "## Alert Events",
                "| Time | Severity | Target | Subject | Delivery |",
                "| --- | --- | --- | --- | --- |",
            ]
        )
        for a in snapshot["alerts"][:50]:
            subj = (a.get("subject") or "").replace("|", "\\|")
            lines.append(
                f"| {a['createdAtText']} | {a['severity']} | `{a['target_type']}:{a['target_id']}` | {subj} | {a['delivery_status']} |"
            )
        lines.append("")

    return "\n".join(lines)
