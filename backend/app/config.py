from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="OPS_", env_file=".env", extra="ignore")

    data_dir: Path = Path(".data")
    monitors_file: Path = Path("config/monitors.yaml")
    site_name: str = "CopyLee Infrastructure"
    ops_url: str = "https://ops.copylee.cn"
    status_url: str = "https://status.copylee.cn"

    # Independent admin authentication (works even if Homepage is down)
    admin_username: str = "admin"
    admin_password: str = ""
    session_secret: str = ""
    session_hours: int = 24
    secure_cookie: bool = True

    # Optional Homepage admin session bridge (local loopback only, 2s timeout)
    homepage_api_url: str = "http://127.0.0.1:8000"
    homepage_bridge_enabled: bool = True

    # Remote host agent authentication token
    agent_token: str = ""

    # Local host collector identity
    local_host_id: str = "gz"
    local_host_collect: bool = True

    # Independent SMTP alerting configuration
    smtp_host: str = ""
    smtp_port: int = 465
    smtp_security: str = "ssl"  # ssl | starttls | plain
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from_name: str = "CopyLee Ops"
    smtp_from_address: str = ""
    alert_to_emails: str = ""  # comma-separated recipient emails

    # Host & certificate alert thresholds
    cpu_alert_threshold: float = 90.0
    memory_alert_threshold: float = 90.0
    disk_alert_threshold: float = 85.0
    cert_warn_days: int = 14
    host_offline_seconds: int = 120
    host_alert_cooldown_minutes: int = 60

    # Background loop toggle (disabled during unit tests)
    scheduler_enabled: bool = True
    allowed_origins: str = "https://ops.copylee.cn,https://status.copylee.cn,http://localhost:5173,http://localhost:5174"

    @property
    def db_path(self) -> Path:
        return self.data_dir / "ops.db"

    @property
    def recipients(self) -> list[str]:
        return [e.strip() for e in self.alert_to_emails.split(",") if e.strip()]

    @property
    def smtp_configured(self) -> bool:
        return bool(self.smtp_host and self.smtp_username and self.smtp_password and self.recipients)

    @property
    def origins(self) -> set[str]:
        return {o.strip().rstrip("/") for o in self.allowed_origins.split(",") if o.strip()}


@dataclass
class MonitorSpec:
    id: str
    name: str
    group: str
    type: str  # http | tcp
    target: str
    description: str = ""
    display_url: str = ""
    expected_status: list[int] = field(default_factory=lambda: [200])
    check_tls: bool = False
    public: bool = True
    host_id: str = "gz"
    is_tunnel: bool = False
    depends_on: list[str] = field(default_factory=list)
    depends_on_hosts: list[str] = field(default_factory=list)
    interval_seconds: int = 30
    timeout_seconds: int = 5
    failure_threshold: int = 3
    recovery_threshold: int = 2
    repeat_alert_minutes: int = 60


@dataclass
class HostSpec:
    id: str
    name: str
    role: str
    region: str = ""
    mode: str = "local"  # local | agent
    specs: str = ""
    tunnel_monitor_id: str = ""


@dataclass
class MonitorConfig:
    monitors: list[MonitorSpec]
    hosts: list[HostSpec]
    defaults: dict[str, Any]


def load_monitor_config(path: Path) -> MonitorConfig:
    if not path.exists():
        return MonitorConfig(monitors=[], hosts=[], defaults={})
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    defaults = raw.get("defaults") or {}
    monitors: list[MonitorSpec] = []
    for item in raw.get("monitors") or []:
        monitors.append(
            MonitorSpec(
                id=str(item["id"]),
                name=str(item["name"]),
                group=str(item.get("group", "Services")),
                type=str(item.get("type", "http")),
                target=str(item["target"]),
                description=str(item.get("description", "")),
                display_url=str(item.get("display_url", "")),
                expected_status=[int(s) for s in item.get("expected_status", [200])],
                check_tls=bool(item.get("check_tls", False)),
                public=bool(item.get("public", True)),
                host_id=str(item.get("host_id", "gz")),
                is_tunnel=bool(item.get("is_tunnel", False)),
                depends_on=[str(d) for d in (item.get("depends_on") or [])],
                depends_on_hosts=[str(h) for h in (item.get("depends_on_hosts") or [])],
                interval_seconds=int(item.get("interval_seconds", defaults.get("interval_seconds", 30))),
                timeout_seconds=int(item.get("timeout_seconds", defaults.get("timeout_seconds", 5))),
                failure_threshold=int(item.get("failure_threshold", defaults.get("failure_threshold", 3))),
                recovery_threshold=int(item.get("recovery_threshold", defaults.get("recovery_threshold", 2))),
                repeat_alert_minutes=int(
                    item.get("repeat_alert_minutes", defaults.get("repeat_alert_minutes", 60))
                ),
            )
        )
    hosts: list[HostSpec] = []
    for item in raw.get("hosts") or []:
        hosts.append(
            HostSpec(
                id=str(item["id"]),
                name=str(item["name"]),
                role=str(item.get("role", "")),
                region=str(item.get("region", "")),
                mode=str(item.get("mode", "agent")),
                specs=str(item.get("specs", "")),
                tunnel_monitor_id=str(item.get("tunnel_monitor_id", "")),
            )
        )
    return MonitorConfig(monitors=monitors, hosts=hosts, defaults=defaults)
