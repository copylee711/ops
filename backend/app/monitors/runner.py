from __future__ import annotations

import asyncio
import logging
import time

import httpx

from app.agents.collector import collect_local_host_metrics
from app.alerts.engine import AlertEngine
from app.config import MonitorConfig, Settings
from app.database import Database
from app.monitors.probes import run_probe

logger = logging.getLogger("copylee.ops.runner")


class MonitorRunner:
    def __init__(self, db: Database, settings: Settings, config: MonitorConfig):
        self.db = db
        self.settings = settings
        self.config = config
        self.engine = AlertEngine(db, settings, monitors=config.monitors)
        self._stop = asyncio.Event()
        self._task: asyncio.Task | None = None
        self._last_run: dict[str, float] = {}
        self._last_host_collect: float = 0.0
        self._last_prune: float = 0.0

    def start(self) -> None:
        if self._task is None:
            self._stop.clear()
            self._task = asyncio.create_task(self._loop(), name="ops-monitor-runner")

    async def stop(self) -> None:
        self._stop.set()
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None

    async def run_once_all(self) -> None:
        async with httpx.AsyncClient(verify=True) as client:
            # Probe upstream (independent) monitors before dependent monitors so root-cause suppression works
            upstream = [s for s in self.config.monitors if not s.depends_on]
            downstream = [s for s in self.config.monitors if s.depends_on]
            if upstream:
                await asyncio.gather(*(self._check_one(s, client) for s in upstream), return_exceptions=True)
            if downstream:
                await asyncio.gather(*(self._check_one(s, client) for s in downstream), return_exceptions=True)

    async def _check_one(self, spec, client: httpx.AsyncClient) -> None:
        try:
            outcome = await run_probe(spec, client)
            await self.engine.process_monitor_probe(spec, outcome)
        except Exception:
            logger.exception("Probe failed for %s", spec.id)

    async def _loop(self) -> None:
        async with httpx.AsyncClient(verify=True) as client:
            while not self._stop.is_set():
                now = time.time()
                due = [
                    spec
                    for spec in self.config.monitors
                    if (now - self._last_run.get(spec.id, 0.0)) >= spec.interval_seconds
                ]
                if due:
                    for spec in due:
                        self._last_run[spec.id] = now
                    upstream = [s for s in due if not s.depends_on]
                    downstream = [s for s in due if s.depends_on]
                    if upstream:
                        await asyncio.gather(*(self._check_one(s, client) for s in upstream), return_exceptions=True)
                    if downstream:
                        await asyncio.gather(*(self._check_one(s, client) for s in downstream), return_exceptions=True)

                if self.settings.local_host_collect and (now - self._last_host_collect) >= 30:
                    self._last_host_collect = now
                    try:
                        metrics = await asyncio.to_thread(
                            collect_local_host_metrics, self.settings.local_host_id
                        )
                        if metrics:
                            self.db.record_host_metrics(metrics)
                            local_host = next(
                                (h for h in self.config.hosts if h.id == self.settings.local_host_id), None
                            )
                            if local_host:
                                await self.engine.process_host_metrics(local_host, metrics)
                    except Exception:
                        logger.exception("Local host metrics collection failed")

                    try:
                        await self.engine.check_host_heartbeats(self.config.hosts, now)
                    except Exception:
                        logger.exception("Host heartbeat check failed")

                if (now - self._last_prune) >= 3600:
                    self._last_prune = now
                    try:
                        self.db.prune_old_data(retention_days=7)
                    except Exception:
                        logger.exception("Prune failed")

                try:
                    await asyncio.wait_for(self._stop.wait(), timeout=5.0)
                except TimeoutError:
                    pass
