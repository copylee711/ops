# CopyLee Ops

Unified private infrastructure operations console (`ops.copylee.cn`), minimalist public service status page (`status.copylee.cn`), and independent SMTP alerting engine for the CopyLee ecosystem.

## Architecture

- **Backend (`backend/`)**: Python 3.12 + FastAPI + SQLite (WAL), inspired by Gatus (declarative YAML probes, 90-day uptime bars, incident management) and Beszel (lightweight host & Docker metrics).
- **Remote Agent (`agent/ops_agent.py`)**: Zero-dependency Python 3 script for NAT/remote compute nodes (e.g. Xi'an 8C8G running Parallax & SSH reverse tunnel).
- **Web Frontends (`web/`)**: Vue 3 + TypeScript + Vite with two isolated entrypoints:
  - `index.html` → `ops.copylee.cn` (private console: Overview, Network Topology, Services & SSL certs, Servers & Docker, Incidents, Alerting)
  - `status.html` → `status.copylee.cn` (public sanitized 90-day uptime & incident status page)
- **Authentication**: Dual-mode — independent Ops admin password login (works even when Homepage is down) + optional seamless Homepage admin session bridge.
- **Email Alerting**: State-machine alerting (3 consecutive failures → `[CRITICAL]`, 2 consecutive recoveries → `[RESOLVED]`, 60m reminder, maintenance mute, CPU/RAM/Disk & SSL <14d alerts) sent directly via SMTP.

## Local Development

```bash
# Backend
cd backend
uv sync --python 3.12
uv run pytest -q
uv run uvicorn app.main:app --port 9100 --reload

# Frontend
cd web
npm install
npm run dev
# Ops Console:  http://localhost:5174/
# Status Page:  http://localhost:5174/status.html
```

## Production Deployment

See `deploy/` for systemd services (`copylee-ops.service`, `copylee-ops-agent.service`), Caddy config (`ops.caddy`), and environment template (`ops.env.example`).
