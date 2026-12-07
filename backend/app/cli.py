from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

from app.config import Settings, load_monitor_config
from app.database import Database
from app.exporter import build_export_snapshot, render_markdown_report
from app.monitors.runner import MonitorRunner

DEFAULT_PROD_ENV = Path("/etc/copylee-ops/ops.env")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="copylee-ops-snapshot",
        description="Generate a sanitized CopyLee Ops diagnostic snapshot directly from the server.",
    )
    p.add_argument(
        "--scope",
        choices=["current", "recent", "anomalies"],
        default="current",
        help="Snapshot scope (default: current)",
    )
    p.add_argument(
        "--hours",
        type=int,
        default=24,
        help="Lookback window in hours for recent/anomalies (1-168, default: 24)",
    )
    p.add_argument(
        "--incident",
        type=int,
        default=None,
        help="Export +/-15m diagnostic window around a specific incident ID",
    )
    p.add_argument(
        "--format",
        choices=["markdown", "md", "json"],
        default="markdown",
        help="Output format (default: markdown)",
    )
    p.add_argument(
        "--summary-only",
        action="store_true",
        help="Omit verbose raw time-series arrays (checks/hostSamples) for compact AI agent context",
    )
    p.add_argument(
        "--live",
        action="store_true",
        help="Run a fresh probe pass across all monitors before generating the snapshot",
    )
    p.add_argument(
        "-o",
        "--output",
        type=Path,
        default=None,
        help="Write output to file instead of stdout",
    )
    p.add_argument(
        "--env-file",
        type=Path,
        default=None,
        help="Path to ops.env (defaults to /etc/copylee-ops/ops.env if present)",
    )
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    env_file = args.env_file
    if env_file is None and DEFAULT_PROD_ENV.exists():
        env_file = DEFAULT_PROD_ENV

    settings = Settings(_env_file=env_file) if env_file else Settings()
    db = Database(settings.db_path)
    cfg = load_monitor_config(settings.monitors_file)

    if args.live:
        runner = MonitorRunner(db, settings, cfg)
        asyncio.run(runner.run_once_all())

    try:
        snapshot = build_export_snapshot(
            db,
            cfg,
            settings,
            scope=args.scope,
            hours=args.hours,
            incident_id=args.incident,
        )
    except KeyError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    if args.summary_only:
        snapshot.pop("checks", None)
        snapshot.pop("hostSamples", None)

    if args.format in ("markdown", "md"):
        text = render_markdown_report(snapshot)
    else:
        text = json.dumps(snapshot, ensure_ascii=False, indent=2)

    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text + "\n", encoding="utf-8")
        print(f"Wrote {args.output} ({len(text.encode('utf-8'))} bytes)", file=sys.stderr)
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
