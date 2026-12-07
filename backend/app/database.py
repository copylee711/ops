from __future__ import annotations

import json
import sqlite3
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

SCHEMA = """
PRAGMA journal_mode=WAL;
PRAGMA synchronous=NORMAL;
PRAGMA foreign_keys=ON;

CREATE TABLE IF NOT EXISTS monitor_state (
    monitor_id TEXT PRIMARY KEY,
    status TEXT NOT NULL DEFAULT 'unknown',
    consecutive_failures INTEGER NOT NULL DEFAULT 0,
    consecutive_successes INTEGER NOT NULL DEFAULT 0,
    last_checked_at REAL,
    last_latency_ms REAL,
    last_status_code INTEGER,
    last_error TEXT NOT NULL DEFAULT '',
    last_alert_at REAL,
    outage_started_at REAL,
    cert_expires_at REAL,
    cert_days_left INTEGER,
    cert_issuer TEXT NOT NULL DEFAULT '',
    cert_subject TEXT NOT NULL DEFAULT '',
    maintenance_until REAL,
    maintenance_note TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS check_results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    monitor_id TEXT NOT NULL,
    checked_at REAL NOT NULL,
    ok INTEGER NOT NULL,
    latency_ms REAL,
    status_code INTEGER,
    error TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_check_results_mon_time ON check_results(monitor_id, checked_at DESC);

CREATE TABLE IF NOT EXISTS daily_stats (
    monitor_id TEXT NOT NULL,
    day TEXT NOT NULL,
    total_checks INTEGER NOT NULL DEFAULT 0,
    ok_checks INTEGER NOT NULL DEFAULT 0,
    latency_sum_ms REAL NOT NULL DEFAULT 0,
    latency_count INTEGER NOT NULL DEFAULT 0,
    max_latency_ms REAL NOT NULL DEFAULT 0,
    PRIMARY KEY (monitor_id, day)
);

CREATE TABLE IF NOT EXISTS host_metrics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    host_id TEXT NOT NULL,
    recorded_at REAL NOT NULL,
    cpu_percent REAL NOT NULL DEFAULT 0,
    memory_percent REAL NOT NULL DEFAULT 0,
    memory_used_mb REAL NOT NULL DEFAULT 0,
    memory_total_mb REAL NOT NULL DEFAULT 0,
    disk_percent REAL NOT NULL DEFAULT 0,
    disk_used_gb REAL NOT NULL DEFAULT 0,
    disk_total_gb REAL NOT NULL DEFAULT 0,
    load_1m REAL NOT NULL DEFAULT 0,
    load_5m REAL NOT NULL DEFAULT 0,
    load_15m REAL NOT NULL DEFAULT 0,
    net_rx_kbps REAL NOT NULL DEFAULT 0,
    net_tx_kbps REAL NOT NULL DEFAULT 0,
    uptime_seconds INTEGER NOT NULL DEFAULT 0,
    containers_json TEXT NOT NULL DEFAULT '[]',
    extra_json TEXT NOT NULL DEFAULT '{}'
);
CREATE INDEX IF NOT EXISTS idx_host_metrics_host_time ON host_metrics(host_id, recorded_at DESC);

CREATE TABLE IF NOT EXISTS incidents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'investigating',
    severity TEXT NOT NULL DEFAULT 'major',
    monitor_id TEXT NOT NULL DEFAULT '',
    is_public INTEGER NOT NULL DEFAULT 1,
    is_auto INTEGER NOT NULL DEFAULT 0,
    message TEXT NOT NULL DEFAULT '',
    started_at REAL NOT NULL,
    resolved_at REAL,
    updated_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_incidents_started ON incidents(started_at DESC);

CREATE TABLE IF NOT EXISTS alert_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at REAL NOT NULL,
    target_type TEXT NOT NULL,
    target_id TEXT NOT NULL,
    severity TEXT NOT NULL,
    event_type TEXT NOT NULL,
    subject TEXT NOT NULL,
    body TEXT NOT NULL,
    channel TEXT NOT NULL DEFAULT 'email',
    delivery_status TEXT NOT NULL DEFAULT 'pending',
    delivery_error TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_alert_events_created ON alert_events(created_at DESC);

CREATE TABLE IF NOT EXISTS alert_cooldowns (
    alert_key TEXT PRIMARY KEY,
    last_sent_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    csrf_token TEXT NOT NULL,
    username TEXT NOT NULL,
    auth_source TEXT NOT NULL DEFAULT 'local',
    created_at REAL NOT NULL,
    expires_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS login_attempts (
    key TEXT PRIMARY KEY,
    window_start REAL NOT NULL,
    failures INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS app_settings (
    key TEXT PRIMARY KEY,
    value_json TEXT NOT NULL,
    updated_at REAL NOT NULL
);
"""


def utc_day(ts: float | None = None) -> str:
    dt = datetime.fromtimestamp(ts if ts is not None else time.time(), tz=UTC)
    return dt.strftime("%Y-%m-%d")


class Database:
    def __init__(self, path: Path):
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        with self.connect() as conn:
            conn.executescript(SCHEMA)

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        with self._lock:
            conn = sqlite3.connect(str(self.path), timeout=15.0, check_same_thread=False)
            conn.row_factory = sqlite3.Row
            try:
                yield conn
                conn.commit()
            except Exception:
                conn.rollback()
                raise
            finally:
                conn.close()

    def get_monitor_state(self, monitor_id: str) -> dict[str, Any]:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM monitor_state WHERE monitor_id = ?", (monitor_id,)
            ).fetchone()
            if row:
                return dict(row)
            return {
                "monitor_id": monitor_id,
                "status": "unknown",
                "consecutive_failures": 0,
                "consecutive_successes": 0,
                "last_checked_at": None,
                "last_latency_ms": None,
                "last_status_code": None,
                "last_error": "",
                "last_alert_at": None,
                "outage_started_at": None,
                "cert_expires_at": None,
                "cert_days_left": None,
                "cert_issuer": "",
                "cert_subject": "",
                "maintenance_until": None,
                "maintenance_note": "",
            }

    def upsert_monitor_state(self, state: dict[str, Any]) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO monitor_state (
                    monitor_id, status, consecutive_failures, consecutive_successes,
                    last_checked_at, last_latency_ms, last_status_code, last_error,
                    last_alert_at, outage_started_at,
                    cert_expires_at, cert_days_left, cert_issuer, cert_subject,
                    maintenance_until, maintenance_note
                ) VALUES (
                    :monitor_id, :status, :consecutive_failures, :consecutive_successes,
                    :last_checked_at, :last_latency_ms, :last_status_code, :last_error,
                    :last_alert_at, :outage_started_at,
                    :cert_expires_at, :cert_days_left, :cert_issuer, :cert_subject,
                    :maintenance_until, :maintenance_note
                )
                ON CONFLICT(monitor_id) DO UPDATE SET
                    status=excluded.status,
                    consecutive_failures=excluded.consecutive_failures,
                    consecutive_successes=excluded.consecutive_successes,
                    last_checked_at=excluded.last_checked_at,
                    last_latency_ms=excluded.last_latency_ms,
                    last_status_code=excluded.last_status_code,
                    last_error=excluded.last_error,
                    last_alert_at=excluded.last_alert_at,
                    outage_started_at=excluded.outage_started_at,
                    cert_expires_at=COALESCE(excluded.cert_expires_at, monitor_state.cert_expires_at),
                    cert_days_left=COALESCE(excluded.cert_days_left, monitor_state.cert_days_left),
                    cert_issuer=CASE WHEN excluded.cert_issuer != '' THEN excluded.cert_issuer ELSE monitor_state.cert_issuer END,
                    cert_subject=CASE WHEN excluded.cert_subject != '' THEN excluded.cert_subject ELSE monitor_state.cert_subject END,
                    maintenance_until=excluded.maintenance_until,
                    maintenance_note=excluded.maintenance_note
                """,
                state,
            )

    def record_check(
        self,
        monitor_id: str,
        checked_at: float,
        ok: bool,
        latency_ms: float | None,
        status_code: int | None,
        error: str,
    ) -> None:
        day = utc_day(checked_at)
        lat = latency_ms if latency_ms is not None else 0.0
        lat_count = 1 if latency_ms is not None else 0
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO check_results (monitor_id, checked_at, ok, latency_ms, status_code, error)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (monitor_id, checked_at, 1 if ok else 0, latency_ms, status_code, error),
            )
            conn.execute(
                """
                INSERT INTO daily_stats (monitor_id, day, total_checks, ok_checks, latency_sum_ms, latency_count, max_latency_ms)
                VALUES (?, ?, 1, ?, ?, ?, ?)
                ON CONFLICT(monitor_id, day) DO UPDATE SET
                    total_checks = total_checks + 1,
                    ok_checks = ok_checks + excluded.ok_checks,
                    latency_sum_ms = latency_sum_ms + excluded.latency_sum_ms,
                    latency_count = latency_count + excluded.latency_count,
                    max_latency_ms = MAX(max_latency_ms, excluded.max_latency_ms)
                """,
                (monitor_id, day, 1 if ok else 0, lat, lat_count, lat),
            )

    def get_recent_checks(self, monitor_id: str, limit: int = 60) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT checked_at, ok, latency_ms, status_code, error
                FROM check_results
                WHERE monitor_id = ?
                ORDER BY checked_at DESC
                LIMIT ?
                """,
                (monitor_id, limit),
            ).fetchall()
            return [dict(r) for r in reversed(rows)]

    def get_daily_stats(self, monitor_id: str, days: int = 90) -> dict[str, dict[str, Any]]:
        cutoff_ts = time.time() - days * 86400
        cutoff_day = utc_day(cutoff_ts)
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT day, total_checks, ok_checks, latency_sum_ms, latency_count, max_latency_ms
                FROM daily_stats
                WHERE monitor_id = ? AND day >= ?
                ORDER BY day ASC
                """,
                (monitor_id, cutoff_day),
            ).fetchall()
            return {r["day"]: dict(r) for r in rows}

    def record_host_metrics(self, payload: dict[str, Any]) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO host_metrics (
                    host_id, recorded_at, cpu_percent, memory_percent,
                    memory_used_mb, memory_total_mb, disk_percent,
                    disk_used_gb, disk_total_gb, load_1m, load_5m, load_15m,
                    net_rx_kbps, net_tx_kbps, uptime_seconds, containers_json, extra_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    payload["host_id"],
                    payload.get("recorded_at", time.time()),
                    float(payload.get("cpu_percent", 0.0)),
                    float(payload.get("memory_percent", 0.0)),
                    float(payload.get("memory_used_mb", 0.0)),
                    float(payload.get("memory_total_mb", 0.0)),
                    float(payload.get("disk_percent", 0.0)),
                    float(payload.get("disk_used_gb", 0.0)),
                    float(payload.get("disk_total_gb", 0.0)),
                    float(payload.get("load_1m", 0.0)),
                    float(payload.get("load_5m", 0.0)),
                    float(payload.get("load_15m", 0.0)),
                    float(payload.get("net_rx_kbps", 0.0)),
                    float(payload.get("net_tx_kbps", 0.0)),
                    int(payload.get("uptime_seconds", 0)),
                    json.dumps(payload.get("containers", []), ensure_ascii=False),
                    json.dumps(payload.get("extra", {}), ensure_ascii=False),
                ),
            )

    def get_latest_host_metrics(self, host_id: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM host_metrics WHERE host_id = ? ORDER BY recorded_at DESC LIMIT 1",
                (host_id,),
            ).fetchone()
            if not row:
                return None
            data = dict(row)
            data["containers"] = json.loads(data.pop("containers_json", "[]") or "[]")
            data["extra"] = json.loads(data.pop("extra_json", "{}") or "{}")
            return data

    def get_host_history(self, host_id: str, limit: int = 60) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT recorded_at, cpu_percent, memory_percent, disk_percent, load_1m, net_rx_kbps, net_tx_kbps
                FROM host_metrics
                WHERE host_id = ?
                ORDER BY recorded_at DESC
                LIMIT ?
                """,
                (host_id, limit),
            ).fetchall()
            return [dict(r) for r in reversed(rows)]

    def create_incident(
        self,
        title: str,
        message: str,
        severity: str = "major",
        status: str = "investigating",
        monitor_id: str = "",
        is_public: bool = True,
        is_auto: bool = False,
        started_at: float | None = None,
    ) -> int:
        now = started_at or time.time()
        with self.connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO incidents (title, status, severity, monitor_id, is_public, is_auto, message, started_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (title, status, severity, monitor_id, 1 if is_public else 0, 1 if is_auto else 0, message, now, now),
            )
            return int(cur.lastrowid)

    def resolve_auto_incident(self, monitor_id: str, note: str = "") -> None:
        now = time.time()
        with self.connect() as conn:
            conn.execute(
                """
                UPDATE incidents
                SET status = 'resolved',
                    resolved_at = ?,
                    updated_at = ?,
                    message = CASE WHEN ? != '' THEN message || char(10) || ? ELSE message END
                WHERE monitor_id = ? AND is_auto = 1 AND status != 'resolved'
                """,
                (now, now, note, note, monitor_id),
            )

    def update_incident(self, incident_id: int, status: str, message: str | None = None) -> bool:
        now = time.time()
        resolved_at = now if status == "resolved" else None
        with self.connect() as conn:
            if message is not None:
                cur = conn.execute(
                    """
                    UPDATE incidents
                    SET status = ?, message = ?, updated_at = ?,
                        resolved_at = COALESCE(?, resolved_at)
                    WHERE id = ?
                    """,
                    (status, message, now, resolved_at, incident_id),
                )
            else:
                cur = conn.execute(
                    """
                    UPDATE incidents
                    SET status = ?, updated_at = ?,
                        resolved_at = COALESCE(?, resolved_at)
                    WHERE id = ?
                    """,
                    (status, now, resolved_at, incident_id),
                )
            return cur.rowcount > 0

    def list_incidents(self, public_only: bool = False, limit: int = 30) -> list[dict[str, Any]]:
        with self.connect() as conn:
            if public_only:
                rows = conn.execute(
                    "SELECT * FROM incidents WHERE is_public = 1 ORDER BY started_at DESC LIMIT ?",
                    (limit,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM incidents ORDER BY started_at DESC LIMIT ?",
                    (limit,),
                ).fetchall()
            return [dict(r) for r in rows]

    def record_alert_event(
        self,
        target_type: str,
        target_id: str,
        severity: str,
        event_type: str,
        subject: str,
        body: str,
        delivery_status: str,
        delivery_error: str = "",
        channel: str = "email",
    ) -> int:
        with self.connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO alert_events (
                    created_at, target_type, target_id, severity, event_type,
                    subject, body, channel, delivery_status, delivery_error
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    time.time(),
                    target_type,
                    target_id,
                    severity,
                    event_type,
                    subject,
                    body,
                    channel,
                    delivery_status,
                    delivery_error,
                ),
            )
            return int(cur.lastrowid)

    def list_alert_events(self, limit: int = 50) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM alert_events ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [dict(r) for r in rows]

    def check_cooldown(self, key: str, cooldown_seconds: int) -> bool:
        """Returns True if allowed to send (not in cooldown)."""
        now = time.time()
        with self.connect() as conn:
            row = conn.execute(
                "SELECT last_sent_at FROM alert_cooldowns WHERE alert_key = ?", (key,)
            ).fetchone()
            if row and (now - float(row["last_sent_at"])) < cooldown_seconds:
                return False
            conn.execute(
                """
                INSERT INTO alert_cooldowns (alert_key, last_sent_at) VALUES (?, ?)
                ON CONFLICT(alert_key) DO UPDATE SET last_sent_at = excluded.last_sent_at
                """,
                (key, now),
            )
            return True

    def clear_cooldown(self, key: str) -> None:
        with self.connect() as conn:
            conn.execute("DELETE FROM alert_cooldowns WHERE alert_key = ?", (key,))

    def prune_old_data(self, retention_days: int = 7) -> None:
        cutoff = time.time() - retention_days * 86400
        with self.connect() as conn:
            conn.execute("DELETE FROM check_results WHERE checked_at < ?", (cutoff,))
            conn.execute("DELETE FROM host_metrics WHERE recorded_at < ?", (cutoff,))
            conn.execute("DELETE FROM sessions WHERE expires_at < ?", (time.time(),))

    def get_incident(self, incident_id: int) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM incidents WHERE id = ?", (incident_id,)).fetchone()
            return dict(row) if row else None

    def get_checks_range(
        self,
        since_ts: float,
        until_ts: float,
        only_anomalies: bool = False,
        high_latency_ms: float = 1500.0,
        limit: int = 5000,
    ) -> list[dict[str, Any]]:
        with self.connect() as conn:
            if only_anomalies:
                rows = conn.execute(
                    """
                    SELECT monitor_id, checked_at, ok, latency_ms, status_code, error
                    FROM check_results
                    WHERE checked_at >= ? AND checked_at <= ?
                      AND (ok = 0 OR latency_ms >= ?)
                    ORDER BY checked_at DESC
                    LIMIT ?
                    """,
                    (since_ts, until_ts, high_latency_ms, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT monitor_id, checked_at, ok, latency_ms, status_code, error
                    FROM check_results
                    WHERE checked_at >= ? AND checked_at <= ?
                    ORDER BY checked_at DESC
                    LIMIT ?
                    """,
                    (since_ts, until_ts, limit),
                ).fetchall()
            return [dict(r) for r in reversed(rows)]

    def get_host_metrics_range(
        self,
        since_ts: float,
        until_ts: float,
        only_anomalies: bool = False,
        cpu_warn: float = 80.0,
        mem_warn: float = 85.0,
        disk_warn: float = 80.0,
        limit: int = 3000,
    ) -> list[dict[str, Any]]:
        with self.connect() as conn:
            if only_anomalies:
                rows = conn.execute(
                    """
                    SELECT host_id, recorded_at, cpu_percent, memory_percent,
                           memory_used_mb, memory_total_mb, disk_percent,
                           disk_used_gb, disk_total_gb, load_1m, load_5m, load_15m,
                           net_rx_kbps, net_tx_kbps, uptime_seconds, containers_json, extra_json
                    FROM host_metrics
                    WHERE recorded_at >= ? AND recorded_at <= ?
                      AND (cpu_percent >= ? OR memory_percent >= ? OR disk_percent >= ?)
                    ORDER BY recorded_at DESC
                    LIMIT ?
                    """,
                    (since_ts, until_ts, cpu_warn, mem_warn, disk_warn, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT host_id, recorded_at, cpu_percent, memory_percent,
                           memory_used_mb, memory_total_mb, disk_percent,
                           disk_used_gb, disk_total_gb, load_1m, load_5m, load_15m,
                           net_rx_kbps, net_tx_kbps, uptime_seconds, containers_json, extra_json
                    FROM host_metrics
                    WHERE recorded_at >= ? AND recorded_at <= ?
                    ORDER BY recorded_at DESC
                    LIMIT ?
                    """,
                    (since_ts, until_ts, limit),
                ).fetchall()
            out = []
            for r in reversed(rows):
                item = dict(r)
                item["containers"] = json.loads(item.pop("containers_json", "[]") or "[]")
                item["extra"] = json.loads(item.pop("extra_json", "{}") or "{}")
                out.append(item)
            return out

    def list_incidents_range(self, since_ts: float, until_ts: float, limit: int = 200) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM incidents
                WHERE started_at <= ? AND (resolved_at IS NULL OR resolved_at >= ? OR started_at >= ?)
                ORDER BY started_at DESC
                LIMIT ?
                """,
                (until_ts, since_ts, since_ts, limit),
            ).fetchall()
            return [dict(r) for r in rows]

    def list_alert_events_range(self, since_ts: float, until_ts: float, limit: int = 500) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM alert_events
                WHERE created_at >= ? AND created_at <= ?
                ORDER BY created_at DESC
                LIMIT ?
                """,
                (since_ts, until_ts, limit),
            ).fetchall()
            return [dict(r) for r in rows]

    def get_setting(self, key: str, default: Any = None) -> Any:
        with self.connect() as conn:
            row = conn.execute("SELECT value_json FROM app_settings WHERE key = ?", (key,)).fetchone()
            if not row:
                return default
            return json.loads(row["value_json"])

    def set_setting(self, key: str, value: Any) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO app_settings (key, value_json, updated_at) VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET value_json = excluded.value_json, updated_at = excluded.updated_at
                """,
                (key, json.dumps(value, ensure_ascii=False), time.time()),
            )
