from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.alerts.engine import AlertEngine
from app.config import HostSpec, MonitorSpec, Settings
from app.database import Database
from app.main import create_app
from app.monitors.probes import ProbeOutcome


@pytest.fixture
def temp_settings(tmp_path: Path) -> Settings:
    monitors_yaml = tmp_path / "monitors.yaml"
    monitors_yaml.write_text(
        """
defaults:
  interval_seconds: 30
  timeout_seconds: 5
  failure_threshold: 3
  recovery_threshold: 2
  repeat_alert_minutes: 60

monitors:
  - id: homepage
    name: Homepage
    group: Core Services
    type: http
    target: https://copylee.cn/api/health
    display_url: https://copylee.cn
    public: true
    host_id: gz
  - id: xa-tunnel
    name: Xi'an SSH Tunnel
    group: Infrastructure
    type: tcp
    target: 127.0.0.1:18081
    public: false
    host_id: xa
    is_tunnel: true

hosts:
  - id: gz
    name: Guangzhou ECS
    role: Public Gateway
    mode: local
  - id: xa
    name: Xi'an Node
    role: Compute
    mode: agent
    tunnel_monitor_id: xa-tunnel
""",
        encoding="utf-8",
    )
    return Settings(
        data_dir=tmp_path / "data",
        monitors_file=monitors_yaml,
        admin_username="admin",
        admin_password="secret-password",
        agent_token="test-agent-token",
        secure_cookie=False,
        homepage_bridge_enabled=False,
        scheduler_enabled=False,
        local_host_collect=False,
    )


@pytest.mark.asyncio
async def test_alert_state_machine_outage_and_recovery(temp_settings: Settings, monkeypatch):
    sent_emails: list[dict] = []

    async def fake_send(settings, *, severity, title, summary, details, recipients=None):
        sent_emails.append({"severity": severity, "title": title})
        return f"[{severity.upper()}] {title}", "sent", ""

    monkeypatch.setattr("app.alerts.engine.send_alert_email", fake_send)

    db = Database(temp_settings.db_path)
    engine = AlertEngine(db, temp_settings)
    spec = MonitorSpec(
        id="parallax",
        name="Parallax",
        group="Projects",
        type="http",
        target="https://parallax.copylee.cn/",
        failure_threshold=3,
        recovery_threshold=2,
        repeat_alert_minutes=60,
    )

    # 1st & 2nd failures -> suspected, no alert yet
    st1 = await engine.process_monitor_probe(spec, ProbeOutcome(ok=False, latency_ms=5000, error="timeout"), now=1000)
    st2 = await engine.process_monitor_probe(spec, ProbeOutcome(ok=False, latency_ms=5000, error="timeout"), now=1030)
    assert st1["status"] == "suspected"
    assert st2["status"] == "suspected"
    assert len(sent_emails) == 0

    # 3rd failure -> outage + critical alert + auto incident
    st3 = await engine.process_monitor_probe(spec, ProbeOutcome(ok=False, latency_ms=5000, error="timeout"), now=1060)
    assert st3["status"] == "outage"
    assert len(sent_emails) == 1
    assert sent_emails[0]["severity"] == "critical"
    incidents = db.list_incidents()
    assert len(incidents) == 1
    assert incidents[0]["status"] == "investigating"

    # 1st recovery -> still outage until 2 consecutive passes
    st4 = await engine.process_monitor_probe(spec, ProbeOutcome(ok=True, latency_ms=42, status_code=200), now=1090)
    assert st4["status"] == "outage"
    assert len(sent_emails) == 1

    # 2nd recovery -> operational + resolved email + incident resolved
    st5 = await engine.process_monitor_probe(spec, ProbeOutcome(ok=True, latency_ms=38, status_code=200), now=1120)
    assert st5["status"] == "operational"
    assert len(sent_emails) == 2
    assert sent_emails[1]["severity"] == "resolved"
    assert db.list_incidents()[0]["status"] == "resolved"


@pytest.mark.asyncio
async def test_host_threshold_alert_with_cooldown(temp_settings: Settings, monkeypatch):
    sent: list[str] = []

    async def fake_send(settings, *, severity, title, summary, details, recipients=None):
        sent.append(title)
        return title, "sent", ""

    monkeypatch.setattr("app.alerts.engine.send_alert_email", fake_send)

    db = Database(temp_settings.db_path)
    engine = AlertEngine(db, temp_settings)
    host = HostSpec(id="xa", name="Xi'an Node", role="Compute")

    await engine.process_host_metrics(host, {"cpu_percent": 15, "memory_percent": 20, "disk_percent": 88})
    await engine.process_host_metrics(host, {"cpu_percent": 15, "memory_percent": 20, "disk_percent": 89})
    # Cooldown prevents duplicate email immediately
    assert len(sent) == 1
    assert "磁盘" in sent[0]


def test_api_public_sanitization_and_ops_auth(temp_settings: Settings):
    app = create_app(temp_settings)
    client = TestClient(app)

    # Health check
    assert client.get("/api/health").json()["ok"] is True

    # Public status must NOT leak private monitors (xa-tunnel) or host metrics
    st_resp = client.get("/api/status/summary")
    assert st_resp.status_code == 200
    body = st_resp.json()
    ids = [s["id"] for s in body["services"]]
    assert ids == ["homepage"]
    assert "hosts" not in body
    assert len(body["services"][0]["days"]) == 90

    # Ops overview requires auth
    assert client.get("/api/ops/overview").status_code == 401

    # Agent heartbeat enforces Bearer token
    assert client.post("/api/agent/heartbeat", json={"host_id": "xa"}).status_code == 401
    hb = client.post(
        "/api/agent/heartbeat",
        headers={"Authorization": "Bearer test-agent-token"},
        json={
            "host_id": "xa",
            "cpu_percent": 12.5,
            "memory_percent": 18.0,
            "memory_used_mb": 1400,
            "memory_total_mb": 7800,
            "disk_percent": 82.0,
            "disk_used_gb": 40.0,
            "disk_total_gb": 49.0,
            "containers": [{"name": "parallax-app-1", "state": "running", "status": "Up 2h"}],
        },
    )
    assert hb.status_code == 200

    # Login to Ops
    login = client.post("/api/ops/auth/login", json={"username": "admin", "password": "secret-password"})
    assert login.status_code == 200
    csrf = login.json()["csrfToken"]

    # Ops overview now works and includes private monitor & xa host metrics
    ov = client.get("/api/ops/overview")
    assert ov.status_code == 200
    ov_data = ov.json()
    mon_ids = [m["id"] for m in ov_data["monitors"]]
    assert "homepage" in mon_ids and "xa-tunnel" in mon_ids
    xa = next(h for h in ov_data["hosts"] if h["id"] == "xa")
    assert xa["online"] is True
    assert xa["metrics"]["containers"][0]["name"] == "parallax-app-1"

    # Creating incident requires CSRF
    assert client.post("/api/ops/incidents", json={"title": "Test"}).status_code == 403
    inc = client.post(
        "/api/ops/incidents",
        headers={"X-CSRF-Token": csrf},
        json={"title": "Planned upgrade", "message": "Brief maintenance", "severity": "maintenance", "status": "scheduled", "is_public": True},
    )
    assert inc.status_code == 200

    # Public status now displays the public incident
    st2 = client.get("/api/status/summary").json()
    assert len(st2["incidents"]) == 1
    assert st2["incidents"][0]["title"] == "Planned upgrade"

    # Export current / recent / anomalies / incident in JSON & Markdown (secret-free)
    exp_cur = client.get("/api/ops/export?scope=current&format=json")
    assert exp_cur.status_code == 200
    assert "attachment;" in exp_cur.headers["content-disposition"]
    cur_json = exp_cur.json()
    assert cur_json["scope"] == "current"
    assert "secret-password" not in exp_cur.text
    assert "test-agent-token" not in exp_cur.text

    exp_anom_md = client.get("/api/ops/export?scope=anomalies&hours=72&format=markdown")
    assert exp_anom_md.status_code == 200
    assert "# CopyLee Infrastructure" in exp_anom_md.text

    inc_id = inc.json()["id"]
    exp_inc = client.get(f"/api/ops/export?incident_id={inc_id}&format=json")
    assert exp_inc.status_code == 200
    assert exp_inc.json()["scope"] == "incident"
    assert exp_inc.json()["focusIncident"]["id"] == inc_id

    # Multi-recipient alert email management
    bad_rec = client.put(
        "/api/ops/alerts/recipients",
        headers={"X-CSRF-Token": csrf},
        json={"recipients": ["not-an-email"]},
    )
    assert bad_rec.status_code == 422

    ok_rec = client.put(
        "/api/ops/alerts/recipients",
        headers={"X-CSRF-Token": csrf},
        json={"recipients": ["ops@example.com", "backup@example.com", "OPS@example.com"]},
    )
    assert ok_rec.status_code == 200
    assert ok_rec.json()["recipients"] == ["ops@example.com", "backup@example.com"]

    ov2 = client.get("/api/ops/overview").json()
    assert ov2["alertConfig"]["recipients"] == ["ops@example.com", "backup@example.com"]


def test_cli_snapshot_export(temp_settings: Settings, tmp_path: Path, capsys):
    from app.cli import main as cli_main

    env_file = tmp_path / "cli.env"
    env_file.write_text(
        f"OPS_DATA_DIR={temp_settings.data_dir.as_posix()}\n"
        f"OPS_MONITORS_FILE={temp_settings.monitors_file.as_posix()}\n"
        "OPS_ADMIN_PASSWORD=top-secret-password\n",
        encoding="utf-8",
    )
    # Initialize DB
    Database(temp_settings.db_path)

    rc = cli_main(["--env-file", str(env_file), "--scope", "current", "--format", "markdown"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "# CopyLee Infrastructure" in out
    assert "top-secret-password" not in out

    out_file = tmp_path / "snap.json"
    rc2 = cli_main(
        [
            "--env-file",
            str(env_file),
            "--scope",
            "recent",
            "--hours",
            "6",
            "--format",
            "json",
            "--summary-only",
            "-o",
            str(out_file),
        ]
    )
    assert rc2 == 0
    assert out_file.exists()
    content = out_file.read_text(encoding="utf-8")
    assert '"scope": "recent"' in content
    assert "top-secret-password" not in content


@pytest.mark.asyncio
async def test_depends_on_suppresses_downstream_alert(temp_settings: Settings, monkeypatch):
    sent: list[dict] = []

    async def fake_send(settings, *, severity, title, summary, details, recipients=None):
        sent.append({"severity": severity, "title": title, "details": details})
        return f"[{severity.upper()}] {title}", "sent", ""

    monkeypatch.setattr("app.alerts.engine.send_alert_email", fake_send)

    db = Database(temp_settings.db_path)
    tunnel = MonitorSpec(
        id="xa-ssh-tunnel",
        name="Xi'an SSH Tunnel",
        group="Infrastructure",
        type="http",
        target="http://127.0.0.1:18081/healthz",
        failure_threshold=2,
        recovery_threshold=2,
    )
    parallax = MonitorSpec(
        id="parallax",
        name="Parallax",
        group="Projects",
        type="http",
        target="https://parallax.copylee.cn/healthz",
        depends_on=["xa-ssh-tunnel"],
        failure_threshold=2,
        recovery_threshold=2,
    )
    engine = AlertEngine(db, temp_settings, monitors=[tunnel, parallax])

    # Upstream tunnel fails 2 times -> outage + 1 email mentioning affected downstream Parallax
    await engine.process_monitor_probe(tunnel, ProbeOutcome(ok=False, latency_ms=10, error="refused"), now=2000)
    await engine.process_monitor_probe(tunnel, ProbeOutcome(ok=False, latency_ms=10, error="refused"), now=2030)
    assert len(sent) == 1
    assert any("Parallax" in v for _, v in sent[0]["details"])

    # Downstream parallax fails 2 times while tunnel is in outage -> NO second email!
    await engine.process_monitor_probe(parallax, ProbeOutcome(ok=False, latency_ms=50, error="502"), now=2031)
    st = await engine.process_monitor_probe(parallax, ProbeOutcome(ok=False, latency_ms=50, error="502"), now=2061)
    assert st["status"] == "outage"
    assert len(sent) == 1
    events = db.list_alert_events()
    assert any(e["delivery_status"] == "suppressed" and e["target_id"] == "parallax" for e in events)


def test_alert_reply_addresses(monkeypatch):
    import runpy
    from unittest.mock import MagicMock

    from app.alerts.mailer import send_smtp_sync

    smtp = MagicMock()
    monkeypatch.setattr("smtplib.SMTP_SSL", smtp)
    monkeypatch.setenv("OPS_SMTP_HOST", "smtp.example.org")
    monkeypatch.setenv("OPS_SMTP_USERNAME", "noreply@copylee.cn")
    monkeypatch.setenv("OPS_SMTP_FROM_ADDRESS", "noreply@copylee.cn")
    monkeypatch.setenv("OPS_SMTP_SECURITY", "ssl")
    monkeypatch.setenv("OPS_SMTP_PASSWORD", "test")
    monkeypatch.setenv("OPS_ALERT_TO_EMAILS", "admin@example.org")
    send_smtp_sync(Settings(), "Test", "Test", "<p>Test</p>")
    watchdog = runpy.run_path(str(Path(__file__).resolve().parents[2] / "agent/ops_watchdog.py"))
    watchdog["send_mail"]("info", "Test", "Test", "https://example.org")
    calls = smtp.return_value.send_message.call_args_list
    assert len(calls) == 2
    for call in calls:
        message = call.args[0]
        assert message["Reply-To"] == "support@copylee.cn"
        assert message["From"].addresses[0].addr_spec == "noreply@copylee.cn"
        assert message["To"] == "admin@example.org"
