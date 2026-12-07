from __future__ import annotations

import time
from typing import Any

from app.alerts.mailer import send_alert_email
from app.config import HostSpec, MonitorSpec, Settings
from app.database import Database
from app.monitors.probes import ProbeOutcome


def _format_duration(seconds: float) -> str:
    sec = max(0, int(seconds))
    if sec < 60:
        return f"{sec}s"
    mins, s = divmod(sec, 60)
    if mins < 60:
        return f"{mins}m {s}s"
    hours, m = divmod(mins, 60)
    return f"{hours}h {m}m"


class AlertEngine:
    """State-machine alerting engine with dependency suppression, recovery confirmation, and maintenance mute."""

    def __init__(self, db: Database, settings: Settings, monitors: list[MonitorSpec] | None = None):
        self.db = db
        self.settings = settings
        self.monitors = monitors or []

    def _find_down_upstream(self, spec: MonitorSpec) -> list[str]:
        down: list[str] = []
        for dep_id in spec.depends_on:
            dep_state = self.db.get_monitor_state(dep_id)
            if dep_state["status"] == "outage":
                down.append(dep_id)
        return down

    def _downstream_names(self, monitor_id: str) -> list[str]:
        return [m.name for m in self.monitors if monitor_id in m.depends_on]

    async def process_monitor_probe(self, spec: MonitorSpec, outcome: ProbeOutcome, now: float | None = None) -> dict[str, Any]:
        ts = now if now is not None else time.time()
        state = self.db.get_monitor_state(spec.id)
        prev_status = state["status"]
        in_maintenance = bool(state.get("maintenance_until") and float(state["maintenance_until"]) > ts)

        state["last_checked_at"] = ts
        state["last_latency_ms"] = outcome.latency_ms
        state["last_status_code"] = outcome.status_code
        state["last_error"] = outcome.error
        if outcome.cert_expires_at is not None:
            state["cert_expires_at"] = outcome.cert_expires_at
            state["cert_days_left"] = outcome.cert_days_left
            state["cert_issuer"] = outcome.cert_issuer
            state["cert_subject"] = outcome.cert_subject

        if outcome.ok:
            state["consecutive_failures"] = 0
            state["consecutive_successes"] = int(state["consecutive_successes"]) + 1

            if prev_status == "outage":
                if state["consecutive_successes"] >= spec.recovery_threshold:
                    duration = _format_duration(ts - (state["outage_started_at"] or ts))
                    state["status"] = "maintenance" if in_maintenance else "operational"
                    state["outage_started_at"] = None
                    state["last_alert_at"] = None
                    self.db.resolve_auto_incident(spec.id, f"服务已自动恢复正常（持续时长 {duration}）。")
                    if not in_maintenance:
                        await self._dispatch(
                            target_type="monitor",
                            target_id=spec.id,
                            severity="resolved",
                            event_type="recovery",
                            title=f"{spec.name} 服务已恢复",
                            summary=f"{spec.name} 已连续 {spec.recovery_threshold} 次通过健康检查，服务恢复正常。",
                            details=[
                                ("服务名称", spec.name),
                                ("监控目标", spec.display_url or spec.target),
                                ("故障持续", duration),
                                ("当前延迟", f"{outcome.latency_ms} ms" if outcome.latency_ms is not None else "-"),
                            ],
                        )
            else:
                state["status"] = "maintenance" if in_maintenance else "operational"
        else:
            state["consecutive_successes"] = 0
            state["consecutive_failures"] = int(state["consecutive_failures"]) + 1

            if state["consecutive_failures"] >= spec.failure_threshold:
                state["status"] = "maintenance" if in_maintenance else "outage"
                if prev_status != "outage":
                    state["outage_started_at"] = ts
                    if not in_maintenance:
                        down_deps = self._find_down_upstream(spec)
                        self.db.create_incident(
                            title=f"{spec.name} 服务异常",
                            message=(
                                f"受上游依赖异常（{', '.join(down_deps)}）影响：{outcome.error or '无响应'}"
                                if down_deps
                                else f"连续 {spec.failure_threshold} 次健康检查失败：{outcome.error or '无响应'}"
                            ),
                            severity="critical",
                            status="investigating",
                            monitor_id=spec.id,
                            is_public=spec.public,
                            is_auto=True,
                            started_at=ts,
                        )
                        state["last_alert_at"] = ts
                        if down_deps:
                            # Suppress duplicate email when root-cause upstream is already alerting
                            self.db.record_alert_event(
                                target_type="monitor",
                                target_id=spec.id,
                                severity="critical",
                                event_type="outage_suppressed",
                                subject=f"[SUPPRESSED] {spec.name} 服务不可用（根因：{', '.join(down_deps)}）",
                                body=f"已抑制重复告警：上游依赖 {', '.join(down_deps)} 已处于中断状态。",
                                delivery_status="suppressed",
                                delivery_error="",
                            )
                        else:
                            details = [
                                ("服务名称", spec.name),
                                ("监控目标", spec.display_url or spec.target),
                                ("失败原因", outcome.error or "连接失败"),
                                ("状态码", str(outcome.status_code) if outcome.status_code else "-"),
                                ("所属节点", spec.host_id),
                            ]
                            affected = self._downstream_names(spec.id)
                            if affected:
                                details.append(("受影响下游服务", ", ".join(affected)))
                            await self._dispatch(
                                target_type="monitor",
                                target_id=spec.id,
                                severity="critical",
                                event_type="outage",
                                title=f"{spec.name} 服务不可用",
                                summary=f"{spec.name} 连续 {spec.failure_threshold} 次探测失败，已触发故障告警。",
                                details=details,
                            )
                elif not in_maintenance:
                    # Repeat reminder every repeat_alert_minutes while still in outage (unless suppressed by upstream)
                    last_alert = state.get("last_alert_at") or 0
                    if (ts - float(last_alert)) >= spec.repeat_alert_minutes * 60 and not self._find_down_upstream(spec):
                        duration = _format_duration(ts - (state["outage_started_at"] or ts))
                        state["last_alert_at"] = ts
                        await self._dispatch(
                            target_type="monitor",
                            target_id=spec.id,
                            severity="critical",
                            event_type="outage_reminder",
                            title=f"{spec.name} 仍处于不可用状态",
                            summary=f"{spec.name} 持续异常已达 {duration}，请尽快排查。",
                            details=[
                                ("服务名称", spec.name),
                                ("监控目标", spec.display_url or spec.target),
                                ("持续时长", duration),
                                ("最近错误", outcome.error or "连接失败"),
                            ],
                        )
            else:
                if prev_status != "outage":
                    state["status"] = "maintenance" if in_maintenance else "suspected"

        # TLS certificate expiry warning
        if outcome.cert_days_left is not None and outcome.cert_days_left < self.settings.cert_warn_days:
            if self.db.check_cooldown(f"cert:{spec.id}", 24 * 3600):
                await self._dispatch(
                    target_type="certificate",
                    target_id=spec.id,
                    severity="warning",
                    event_type="cert_expiring",
                    title=f"{spec.name} SSL 证书即将过期",
                    summary=f"{spec.display_url or spec.target} 的 HTTPS 证书仅剩 {outcome.cert_days_left} 天过期。",
                    details=[
                        ("域名/服务", spec.name),
                        ("剩余天数", f"{outcome.cert_days_left} 天"),
                        ("签发机构", outcome.cert_issuer or "-"),
                    ],
                )

        self.db.upsert_monitor_state(state)
        self.db.record_check(spec.id, ts, outcome.ok, outcome.latency_ms, outcome.status_code, outcome.error)
        return state

    async def process_host_metrics(self, host: HostSpec, metrics: dict[str, Any]) -> None:
        cooldown = self.settings.host_alert_cooldown_minutes * 60
        checks = [
            ("cpu", float(metrics.get("cpu_percent", 0)), self.settings.cpu_alert_threshold, "CPU 使用率过高"),
            ("memory", float(metrics.get("memory_percent", 0)), self.settings.memory_alert_threshold, "内存使用率过高"),
            ("disk", float(metrics.get("disk_percent", 0)), self.settings.disk_alert_threshold, "磁盘空间告急"),
        ]
        for metric_key, value, threshold, label in checks:
            key = f"host:{host.id}:{metric_key}"
            if value >= threshold:
                if self.db.check_cooldown(key, cooldown):
                    await self._dispatch(
                        target_type="host",
                        target_id=host.id,
                        severity="warning",
                        event_type=f"host_{metric_key}_high",
                        title=f"{host.name} {label} ({value:.1f}%)",
                        summary=f"节点 {host.name} ({host.id}) 的 {metric_key.upper()} 使用率达到 {value:.1f}%，超过阈值 {threshold:.0f}%。",
                        details=[
                            ("节点", f"{host.name} ({host.id})"),
                            ("当前指标", f"{metric_key.upper()} {value:.1f}%"),
                            ("告警阈值", f"{threshold:.0f}%"),
                            ("Load Avg", f"{metrics.get('load_1m', 0):.2f} / {metrics.get('load_5m', 0):.2f}"),
                        ],
                    )
            elif value < threshold - 10:
                self.db.clear_cooldown(key)

    async def check_host_heartbeats(self, hosts: list[HostSpec], now: float | None = None) -> None:
        ts = now if now is not None else time.time()
        for host in hosts:
            if host.mode != "agent":
                continue
            latest = self.db.get_latest_host_metrics(host.id)
            if not latest:
                continue
            age = ts - float(latest["recorded_at"])
            key = f"host:{host.id}:offline"
            if age > self.settings.host_offline_seconds:
                if self.db.check_cooldown(key, self.settings.host_alert_cooldown_minutes * 60):
                    await self._dispatch(
                        target_type="host",
                        target_id=host.id,
                        severity="critical",
                        event_type="host_offline",
                        title=f"服务器心跳丢失：{host.name}",
                        summary=f"节点 {host.name} ({host.id}) 已超过 {_format_duration(age)} 未上报心跳。",
                        details=[
                            ("节点", f"{host.name} ({host.id})"),
                            ("角色", host.role),
                            ("失联时长", _format_duration(age)),
                        ],
                    )
            else:
                self.db.clear_cooldown(key)

    async def _dispatch(
        self,
        *,
        target_type: str,
        target_id: str,
        severity: str,
        event_type: str,
        title: str,
        summary: str,
        details: list[tuple[str, str]],
    ) -> None:
        saved_recipients = self.db.get_setting("alert_recipients")
        recipients = (
            [str(e).strip() for e in saved_recipients if str(e).strip()]
            if isinstance(saved_recipients, list)
            else self.settings.recipients
        )
        subject, status, err = await send_alert_email(
            self.settings,
            severity=severity,
            title=title,
            summary=summary,
            details=details,
            recipients=recipients,
        )
        self.db.record_alert_event(
            target_type=target_type,
            target_id=target_id,
            severity=severity,
            event_type=event_type,
            subject=subject,
            body=summary,
            delivery_status=status,
            delivery_error=err,
        )
