from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import Settings, load_monitor_config
from app.database import Database
from app.monitors.runner import MonitorRunner
from app.routes import agent, ops, public


def create_app(settings: Settings | None = None) -> FastAPI:
    cfg_settings = settings or Settings()
    db = Database(cfg_settings.db_path)
    monitor_config = load_monitor_config(cfg_settings.monitors_file)
    runner = MonitorRunner(db, cfg_settings, monitor_config)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if cfg_settings.scheduler_enabled:
            runner.start()
        try:
            yield
        finally:
            await runner.stop()

    app = FastAPI(title="CopyLee Ops API", version="0.1.0", lifespan=lifespan)
    app.state.settings = cfg_settings
    app.state.db = db
    app.state.monitor_config = monitor_config
    app.state.runner = runner

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(cfg_settings.origins),
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "X-CSRF-Token", "Authorization"],
    )

    app.include_router(public.router)
    app.include_router(ops.router)
    app.include_router(agent.router)

    @app.get("/api/health")
    async def health() -> dict[str, Any]:
        return {"ok": True, "service": "copylee-ops"}

    return app


app = create_app()
