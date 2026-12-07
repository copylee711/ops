from __future__ import annotations

import hmac
import time
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from app.config import MonitorConfig, Settings
from app.database import Database

router = APIRouter(prefix="/api/agent", tags=["agent"])


class ContainerItem(BaseModel):
    name: str
    state: str
    status: str


class HeartbeatPayload(BaseModel):
    host_id: str = Field(min_length=1, max_length=64)
    recorded_at: float | None = None
    cpu_percent: float = 0.0
    memory_percent: float = 0.0
    memory_used_mb: float = 0.0
    memory_total_mb: float = 0.0
    disk_percent: float = 0.0
    disk_used_gb: float = 0.0
    disk_total_gb: float = 0.0
    load_1m: float = 0.0
    load_5m: float = 0.0
    load_15m: float = 0.0
    net_rx_kbps: float = 0.0
    net_tx_kbps: float = 0.0
    uptime_seconds: int = 0
    containers: list[ContainerItem] = Field(default_factory=list)
    extra: dict[str, Any] = Field(default_factory=dict)


@router.post("/heartbeat")
async def ingest_heartbeat(payload: HeartbeatPayload, request: Request) -> dict[str, Any]:
    settings: Settings = request.app.state.settings
    if not settings.agent_token:
        raise HTTPException(503, "Agent token not configured")
    auth_header = request.headers.get("authorization", "")
    expected = f"Bearer {settings.agent_token}"
    if not hmac.compare_digest(auth_header, expected):
        raise HTTPException(401, "Invalid agent token")

    db: Database = request.app.state.db
    cfg: MonitorConfig = request.app.state.monitor_config
    runner = request.app.state.runner

    data = payload.model_dump()
    data["recorded_at"] = time.time()
    db.record_host_metrics(data)

    host_spec = next((h for h in cfg.hosts if h.id == payload.host_id), None)
    if host_spec:
        await runner.engine.process_host_metrics(host_spec, data)

    return {"ok": True, "receivedAt": data["recorded_at"]}
