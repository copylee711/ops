#!/usr/bin/env python3
"""CopyLee Ops Lightweight Host Agent (zero third-party dependencies).

Collects CPU, memory, disk, load, network throughput, uptime, systemd tunnel
status, and Docker container status, then pushes a heartbeat every 30s to
CopyLee Ops (/api/agent/heartbeat).
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request

OPS_URL = os.environ.get("OPS_AGENT_URL", "https://ops.copylee.cn/api/agent/heartbeat").strip()
AGENT_TOKEN = os.environ.get("OPS_AGENT_TOKEN", "").strip()
HOST_ID = os.environ.get("OPS_HOST_ID", "xa").strip()
INTERVAL = int(os.environ.get("OPS_AGENT_INTERVAL", "30"))
WATCH_UNIT = os.environ.get("OPS_WATCH_SYSTEMD_UNIT", "agent-tunnel.service").strip()

_prev_cpu: tuple[int, int] | None = None
_prev_net: tuple[float, int, int] | None = None


def read_cpu() -> float:
    global _prev_cpu
    try:
        with open("/proc/stat", "r", encoding="utf-8") as f:
            parts = [int(x) for x in f.readline().split()[1:9]]
        idle, total = parts[3] + parts[4], sum(parts)
        if _prev_cpu is None:
            _prev_cpu = (idle, total)
            time.sleep(0.2)
            with open("/proc/stat", "r", encoding="utf-8") as f:
                parts = [int(x) for x in f.readline().split()[1:9]]
            idle, total = parts[3] + parts[4], sum(parts)
        pi, pt = _prev_cpu
        _prev_cpu = (idle, total)
        dt = total - pt
        return round(max(0.0, min(100.0, (1.0 - (idle - pi) / dt) * 100.0)), 1) if dt > 0 else 0.0
    except Exception:
        return 0.0


def read_mem() -> tuple[float, float, float]:
    info: dict[str, int] = {}
    try:
        with open("/proc/meminfo", "r", encoding="utf-8") as f:
            for line in f:
                if ":" in line:
                    k, v = line.split(":", 1)
                    info[k.strip()] = int(v.strip().split()[0])
        total = info.get("MemTotal", 0)
        avail = info.get("MemAvailable", info.get("MemFree", 0))
        if total <= 0:
            return 0.0, 0.0, 0.0
        used = max(0, total - avail)
        return round(used / total * 100.0, 1), round(used / 1024.0, 1), round(total / 1024.0, 1)
    except Exception:
        return 0.0, 0.0, 0.0


def read_net() -> tuple[float, float]:
    global _prev_net
    try:
        rx, tx = 0, 0
        with open("/proc/net/dev", "r", encoding="utf-8") as f:
            for line in f.readlines()[2:]:
                if ":" not in line:
                    continue
                iface, rest = line.split(":", 1)
                iface = iface.strip()
                if iface == "lo" or iface.startswith(("docker", "br-", "veth")):
                    continue
                cols = rest.split()
                if len(cols) >= 9:
                    rx += int(cols[0])
                    tx += int(cols[8])
        now = time.time()
        if _prev_net is None:
            _prev_net = (now, rx, tx)
            return 0.0, 0.0
        pt, prx, ptx = _prev_net
        _prev_net = (now, rx, tx)
        dt = max(0.5, now - pt)
        return round(max(0, rx - prx) / 1024.0 / dt, 1), round(max(0, tx - ptx) / 1024.0 / dt, 1)
    except Exception:
        return 0.0, 0.0


def read_containers() -> list[dict[str, str]]:
    if not shutil.which("docker"):
        return []
    try:
        out = subprocess.check_output(
            ["docker", "ps", "--format", "{{.Names}}\t{{.State}}\t{{.Status}}"],
            timeout=5,
            stderr=subprocess.DEVNULL,
            text=True,
        )
        return [
            {"name": p[0], "state": p[1], "status": p[2]}
            for line in out.strip().splitlines()
            if len(p := line.split("\t")) >= 3
        ]
    except Exception:
        return []


def read_unit_info(unit: str, host_uptime_sec: int) -> dict:
    if not unit or not shutil.which("systemctl"):
        return {}
    try:
        out = subprocess.check_output(
            [
                "systemctl",
                "show",
                unit,
                "--property=ActiveState,NRestarts,ActiveEnterTimestampMonotonic",
                "--no-pager",
            ],
            text=True,
            timeout=3,
        )
        kv = {}
        for line in out.strip().splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                kv[k.strip()] = v.strip()
        state = kv.get("ActiveState", "unknown")
        restarts = int(kv.get("NRestarts", "0") or 0)
        enter_us = int(kv.get("ActiveEnterTimestampMonotonic", "0") or 0)
        unit_uptime = max(0, host_uptime_sec - int(enter_us / 1_000_000)) if enter_us > 0 and state == "active" else 0
        return {
            "tunnel_unit": unit,
            "tunnel_unit_state": state,
            "tunnel_restarts": restarts,
            "tunnel_uptime_seconds": unit_uptime,
        }
    except Exception:
        return {"tunnel_unit": unit, "tunnel_unit_state": "unknown"}


def read_watchdog_status() -> dict:
    path = "/var/lib/copylee-ops/watchdog-state.json"
    if not os.path.exists(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            st = json.load(f)
        return {
            "watchdog_last_run_at": st.get("last_run_at"),
            "watchdog_targets": {
                k: {"status": v.get("status"), "latency_ms": v.get("last_latency_ms")}
                for k, v in (st.get("targets") or {}).items()
            },
        }
    except Exception:
        return {}


def collect() -> dict:
    mem_pct, mem_used, mem_total = read_mem()
    disk = shutil.disk_usage("/")
    l1, l5, l15 = os.getloadavg()
    rx, tx = read_net()
    try:
        with open("/proc/uptime", "r", encoding="utf-8") as f:
            uptime = int(float(f.read().split()[0]))
    except Exception:
        uptime = 0
    extra = {}
    if WATCH_UNIT:
        extra.update(read_unit_info(WATCH_UNIT, uptime))
    extra.update(read_watchdog_status())
    return {
        "host_id": HOST_ID,
        "recorded_at": time.time(),
        "cpu_percent": read_cpu(),
        "memory_percent": mem_pct,
        "memory_used_mb": mem_used,
        "memory_total_mb": mem_total,
        "disk_percent": round(disk.used / disk.total * 100.0, 1) if disk.total else 0.0,
        "disk_used_gb": round(disk.used / (1024**3), 1),
        "disk_total_gb": round(disk.total / (1024**3), 1),
        "load_1m": round(l1, 2),
        "load_5m": round(l5, 2),
        "load_15m": round(l15, 2),
        "net_rx_kbps": rx,
        "net_tx_kbps": tx,
        "uptime_seconds": uptime,
        "containers": read_containers(),
        "extra": extra,
    }


def push(payload: dict) -> None:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        OPS_URL,
        data=data,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {AGENT_TOKEN}",
            "User-Agent": f"CopyLee-Ops-Agent/{HOST_ID}",
        },
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        if resp.status >= 300:
            raise RuntimeError(f"HTTP {resp.status}")


def main() -> int:
    if not AGENT_TOKEN:
        print("OPS_AGENT_TOKEN is required", file=sys.stderr)
        return 1
    print(f"CopyLee Ops Agent started for host={HOST_ID} -> {OPS_URL} every {INTERVAL}s", flush=True)
    while True:
        try:
            payload = collect()
            push(payload)
        except Exception as exc:
            print(f"[warn] heartbeat failed: {exc}", file=sys.stderr, flush=True)
        time.sleep(INTERVAL)


if __name__ == "__main__":
    raise SystemExit(main())
