#!/usr/bin/env python3
"""Independent Watchdog for CopyLee Ops & Public Gateway (runs on xa).

Monitors ops.copylee.cn and copylee.cn from outside gz so that if the primary
gateway or Ops itself goes down, alerts are still delivered via independent SMTP.
Zero third-party dependencies.
"""

from __future__ import annotations

import json
import os
import smtplib
import ssl
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from email.utils import formataddr
from pathlib import Path

CST = timezone(timedelta(hours=8))

STATE_FILE = Path(os.environ.get("WATCHDOG_STATE_FILE", "/var/lib/copylee-ops/watchdog-state.json"))
TARGETS = [
    ("ops", "CopyLee Ops", os.environ.get("WATCHDOG_OPS_URL", "https://ops.copylee.cn/api/health")),
    ("homepage", "CopyLee Gateway (copylee.cn)", os.environ.get("WATCHDOG_HOMEPAGE_URL", "https://copylee.cn/api/health")),
]
FAIL_THRESHOLD = int(os.environ.get("WATCHDOG_FAIL_THRESHOLD", "3"))
RECOVER_THRESHOLD = int(os.environ.get("WATCHDOG_RECOVER_THRESHOLD", "2"))
REPEAT_MINUTES = int(os.environ.get("WATCHDOG_REPEAT_MINUTES", "60"))
TIMEOUT_SEC = float(os.environ.get("WATCHDOG_TIMEOUT", "8"))

SMTP_HOST = os.environ.get("OPS_SMTP_HOST", "").strip()
SMTP_PORT = int(os.environ.get("OPS_SMTP_PORT", "465"))
SMTP_SECURITY = os.environ.get("OPS_SMTP_SECURITY", "ssl").strip().lower()
SMTP_USER = os.environ.get("OPS_SMTP_USERNAME", "").strip()
SMTP_PASS = os.environ.get("OPS_SMTP_PASSWORD", "").strip()
SMTP_FROM_NAME = os.environ.get("OPS_SMTP_FROM_NAME", "CopyLee Ops Watchdog (xa)").strip()
SMTP_FROM_ADDR = os.environ.get("OPS_SMTP_FROM_ADDRESS", SMTP_USER).strip()
RECIPIENTS = [e.strip() for e in os.environ.get("OPS_ALERT_TO_EMAILS", "").split(",") if e.strip()]


def now_cst() -> str:
    return datetime.now(CST).strftime("%Y-%m-%d %H:%M:%S CST")


def load_state() -> dict:
    if STATE_FILE.exists():
        try:
            return json.loads(STATE_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"last_run_at": None, "targets": {}}


def save_state(state: dict) -> None:
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = STATE_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, STATE_FILE)


def probe(url: str) -> tuple[bool, float, str]:
    t0 = time.perf_counter()
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "CopyLee-Ops-Watchdog/1.0"})
        with urllib.request.urlopen(req, timeout=TIMEOUT_SEC) as resp:
            lat = round((time.perf_counter() - t0) * 1000.0, 1)
            ok = 200 <= resp.status < 300
            return ok, lat, "" if ok else f"HTTP {resp.status}"
    except Exception as exc:
        lat = round((time.perf_counter() - t0) * 1000.0, 1)
        return False, lat, str(exc)[:240]


def send_mail(severity: str, title: str, summary: str, url: str, err: str = "") -> None:
    if not (SMTP_HOST and SMTP_USER and SMTP_PASS and RECIPIENTS):
        print(f"[warn] SMTP not configured; skipping {severity} email: {title}", file=sys.stderr)
        return
    label = severity.upper()
    msg = EmailMessage()
    msg["Subject"] = f"[{label}] {title} — CopyLee Watchdog (xa)"
    msg["Reply-To"] = "support@copylee.cn"
    msg["From"] = formataddr((SMTP_FROM_NAME, SMTP_FROM_ADDR or SMTP_USER))
    msg["To"] = ", ".join(RECIPIENTS)
    body = (
        f"CopyLee External Watchdog (xa -> gz)\n"
        f"级别: {label}\n"
        f"标题: {title}\n\n"
        f"{summary}\n\n"
        f"- 探测目标: {url}\n"
        f"- 探测节点: xa (Xi'an Compute Node)\n"
        f"- 错误信息: {err or '无'}\n"
        f"- 时间: {now_cst()}\n"
    )
    msg.set_content(body)
    ctx = ssl.create_default_context()
    if SMTP_SECURITY == "ssl":
        client = smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, context=ctx, timeout=20)
    else:
        client = smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=20)
    with client:
        if SMTP_SECURITY == "starttls":
            client.starttls(context=ctx)
        client.login(SMTP_USER, SMTP_PASS)
        client.send_message(msg)


def main() -> int:
    now = time.time()
    state = load_state()
    state["last_run_at"] = now
    targets_state = state.setdefault("targets", {})

    for tid, name, url in TARGETS:
        ok, lat, err = probe(url)
        st = targets_state.setdefault(
            tid,
            {
                "status": "operational",
                "consecutive_failures": 0,
                "consecutive_successes": 0,
                "last_alert_at": None,
                "outage_started_at": None,
            },
        )
        prev = st["status"]
        st["last_checked_at"] = now
        st["last_latency_ms"] = lat
        st["last_error"] = err

        if ok:
            st["consecutive_failures"] = 0
            st["consecutive_successes"] = int(st.get("consecutive_successes", 0)) + 1
            if prev == "outage" and st["consecutive_successes"] >= RECOVER_THRESHOLD:
                st["status"] = "operational"
                st["outage_started_at"] = None
                st["last_alert_at"] = None
                send_mail(
                    "resolved",
                    f"{name} 已恢复连通",
                    f"外部守护节点 (xa) 已连续 {RECOVER_THRESHOLD} 次探测恢复正常（当前延迟 {lat} ms）。",
                    url,
                )
            elif prev != "outage":
                st["status"] = "operational"
        else:
            st["consecutive_successes"] = 0
            st["consecutive_failures"] = int(st.get("consecutive_failures", 0)) + 1
            if st["consecutive_failures"] >= FAIL_THRESHOLD:
                st["status"] = "outage"
                if prev != "outage":
                    st["outage_started_at"] = now
                    st["last_alert_at"] = now
                    send_mail(
                        "critical",
                        f"{name} 失联（来自 xa 外部守护）",
                        f"独立守护节点 (xa) 连续 {FAIL_THRESHOLD} 次无法访问 {name}，请立即排查广州网关 (gz) 或 Ops 服务。",
                        url,
                        err,
                    )
                else:
                    last_alert = st.get("last_alert_at") or 0
                    if (now - float(last_alert)) >= REPEAT_MINUTES * 60:
                        st["last_alert_at"] = now
                        send_mail(
                            "critical",
                            f"{name} 仍处于失联状态",
                            f"外部守护节点 (xa) 探测 {name} 依然失败，请尽快处理。",
                            url,
                            err,
                        )
            elif prev != "outage":
                st["status"] = "suspected"

    save_state(state)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
