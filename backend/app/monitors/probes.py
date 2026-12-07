from __future__ import annotations

import asyncio
import socket
import ssl
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from urllib.parse import urlsplit

import httpx

from app.config import MonitorSpec


@dataclass
class ProbeOutcome:
    ok: bool
    latency_ms: float | None
    status_code: int | None = None
    error: str = ""
    cert_expires_at: float | None = None
    cert_days_left: int | None = None
    cert_issuer: str = ""
    cert_subject: str = ""


def _inspect_tls_cert_sync(host: str, port: int = 443, timeout: float = 5.0) -> tuple[float | None, int | None, str, str]:
    ctx = ssl.create_default_context()
    with socket.create_connection((host, port), timeout=timeout) as raw_sock:
        with ctx.wrap_socket(raw_sock, server_hostname=host) as ssock:
            cert = ssock.getpeercert()
            if not cert:
                return None, None, "", ""
            not_after = cert.get("notAfter")
            expires_at = None
            days_left = None
            if not_after:
                dt = datetime.strptime(not_after, "%b %d %H:%M:%S %Y %Z").replace(tzinfo=UTC)
                expires_at = dt.timestamp()
                days_left = int((expires_at - time.time()) // 86400)
            issuer_parts = []
            for rdn in cert.get("issuer", ()):
                for k, v in rdn:
                    if k in ("organizationName", "commonName"):
                        issuer_parts.append(v)
            subject_cn = ""
            for rdn in cert.get("subject", ()):
                for k, v in rdn:
                    if k == "commonName":
                        subject_cn = v
            return expires_at, days_left, " / ".join(dict.fromkeys(issuer_parts)), subject_cn


async def probe_http(spec: MonitorSpec, client: httpx.AsyncClient) -> ProbeOutcome:
    start = time.perf_counter()
    try:
        resp = await client.get(
            spec.target,
            timeout=spec.timeout_seconds,
            follow_redirects=False,
            headers={"User-Agent": "CopyLee-Ops-Monitor/1.0"},
        )
        latency_ms = round((time.perf_counter() - start) * 1000.0, 1)
        ok = resp.status_code in spec.expected_status
        error = "" if ok else f"Unexpected HTTP status {resp.status_code}"
        outcome = ProbeOutcome(ok=ok, latency_ms=latency_ms, status_code=resp.status_code, error=error)
    except Exception as exc:
        latency_ms = round((time.perf_counter() - start) * 1000.0, 1)
        outcome = ProbeOutcome(ok=False, latency_ms=latency_ms, status_code=None, error=str(exc)[:240])

    if spec.check_tls and spec.target.startswith("https://"):
        parts = urlsplit(spec.target)
        host = parts.hostname
        port = parts.port or 443
        if host:
            try:
                exp, days, issuer, subject = await asyncio.to_thread(
                    _inspect_tls_cert_sync, host, port, float(spec.timeout_seconds)
                )
                outcome.cert_expires_at = exp
                outcome.cert_days_left = days
                outcome.cert_issuer = issuer
                outcome.cert_subject = subject
            except Exception:
                pass
    return outcome


async def probe_tcp(spec: MonitorSpec) -> ProbeOutcome:
    start = time.perf_counter()
    try:
        host, port_str = spec.target.rsplit(":", 1)
        port = int(port_str)
        reader, writer = await asyncio.wait_for(
            asyncio.open_connection(host, port), timeout=spec.timeout_seconds
        )
        latency_ms = round((time.perf_counter() - start) * 1000.0, 1)
        writer.close()
        try:
            await writer.wait_closed()
        except Exception:
            pass
        return ProbeOutcome(ok=True, latency_ms=latency_ms)
    except Exception as exc:
        latency_ms = round((time.perf_counter() - start) * 1000.0, 1)
        return ProbeOutcome(ok=False, latency_ms=latency_ms, error=str(exc)[:240])


async def run_probe(spec: MonitorSpec, client: httpx.AsyncClient) -> ProbeOutcome:
    if spec.type == "tcp":
        return await probe_tcp(spec)
    return await probe_http(spec, client)
