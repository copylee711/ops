from __future__ import annotations

import os
import shutil
import subprocess
import time
from typing import Any

_prev_cpu: tuple[int, int] | None = None
_prev_net: tuple[float, int, int] | None = None


def _read_cpu_percent() -> float:
    global _prev_cpu
    if not os.path.exists("/proc/stat"):
        return 0.0
    try:
        with open("/proc/stat", encoding="utf-8") as f:
            line = f.readline()
        parts = [int(x) for x in line.split()[1:9]]
        idle = parts[3] + parts[4]
        total = sum(parts)
        if _prev_cpu is None:
            _prev_cpu = (idle, total)
            time.sleep(0.15)
            with open("/proc/stat", encoding="utf-8") as f:
                line = f.readline()
            parts = [int(x) for x in line.split()[1:9]]
            idle, total = parts[3] + parts[4], sum(parts)
        prev_idle, prev_total = _prev_cpu
        _prev_cpu = (idle, total)
        dt = total - prev_total
        di = idle - prev_idle
        if dt <= 0:
            return 0.0
        return round(max(0.0, min(100.0, (1.0 - di / dt) * 100.0)), 1)
    except Exception:
        return 0.0


def _read_meminfo() -> tuple[float, float, float]:
    if not os.path.exists("/proc/meminfo"):
        return 0.0, 0.0, 0.0
    info: dict[str, int] = {}
    try:
        with open("/proc/meminfo", encoding="utf-8") as f:
            for line in f:
                if ":" in line:
                    k, v = line.split(":", 1)
                    info[k.strip()] = int(v.strip().split()[0])
        total_kb = info.get("MemTotal", 0)
        avail_kb = info.get("MemAvailable", info.get("MemFree", 0))
        if total_kb <= 0:
            return 0.0, 0.0, 0.0
        used_kb = max(0, total_kb - avail_kb)
        pct = round((used_kb / total_kb) * 100.0, 1)
        return pct, round(used_kb / 1024.0, 1), round(total_kb / 1024.0, 1)
    except Exception:
        return 0.0, 0.0, 0.0


def _read_loadavg() -> tuple[float, float, float]:
    try:
        l1, l5, l15 = os.getloadavg()
        return round(l1, 2), round(l5, 2), round(l15, 2)
    except Exception:
        return 0.0, 0.0, 0.0


def _read_uptime() -> int:
    if not os.path.exists("/proc/uptime"):
        return 0
    try:
        with open("/proc/uptime", encoding="utf-8") as f:
            return int(float(f.read().split()[0]))
    except Exception:
        return 0


def _read_net_kbps() -> tuple[float, float]:
    global _prev_net
    if not os.path.exists("/proc/net/dev"):
        return 0.0, 0.0
    try:
        rx_total, tx_total = 0, 0
        with open("/proc/net/dev", encoding="utf-8") as f:
            for line in f.readlines()[2:]:
                if ":" not in line:
                    continue
                iface, rest = line.split(":", 1)
                iface = iface.strip()
                if iface == "lo" or iface.startswith(("docker", "br-", "veth")):
                    continue
                cols = rest.split()
                if len(cols) >= 9:
                    rx_total += int(cols[0])
                    tx_total += int(cols[8])
        now = time.time()
        if _prev_net is None:
            _prev_net = (now, rx_total, tx_total)
            return 0.0, 0.0
        prev_t, prev_rx, prev_tx = _prev_net
        _prev_net = (now, rx_total, tx_total)
        dt = max(0.5, now - prev_t)
        rx_kbps = round(max(0, rx_total - prev_rx) / 1024.0 / dt, 1)
        tx_kbps = round(max(0, tx_total - prev_tx) / 1024.0 / dt, 1)
        return rx_kbps, tx_kbps
    except Exception:
        return 0.0, 0.0


def _read_docker_containers() -> list[dict[str, str]]:
    if not shutil.which("docker"):
        return []
    try:
        out = subprocess.check_output(
            ["docker", "ps", "--format", "{{.Names}}\t{{.State}}\t{{.Status}}"],
            timeout=5,
            stderr=subprocess.DEVNULL,
            text=True,
        )
        items = []
        for line in out.strip().splitlines():
            parts = line.split("\t")
            if len(parts) >= 3:
                items.append({"name": parts[0], "state": parts[1], "status": parts[2]})
        return items
    except Exception:
        return []


def collect_local_host_metrics(host_id: str) -> dict[str, Any]:
    cpu = _read_cpu_percent()
    mem_pct, mem_used, mem_total = _read_meminfo()
    disk = shutil.disk_usage("/")
    disk_total_gb = round(disk.total / (1024**3), 1)
    disk_used_gb = round(disk.used / (1024**3), 1)
    disk_pct = round((disk.used / disk.total) * 100.0, 1) if disk.total else 0.0
    l1, l5, l15 = _read_loadavg()
    rx_kbps, tx_kbps = _read_net_kbps()
    uptime = _read_uptime()
    containers = _read_docker_containers()
    return {
        "host_id": host_id,
        "recorded_at": time.time(),
        "cpu_percent": cpu,
        "memory_percent": mem_pct,
        "memory_used_mb": mem_used,
        "memory_total_mb": mem_total,
        "disk_percent": disk_pct,
        "disk_used_gb": disk_used_gb,
        "disk_total_gb": disk_total_gb,
        "load_1m": l1,
        "load_5m": l5,
        "load_15m": l15,
        "net_rx_kbps": rx_kbps,
        "net_tx_kbps": tx_kbps,
        "uptime_seconds": uptime,
        "containers": containers,
        "extra": {},
    }
