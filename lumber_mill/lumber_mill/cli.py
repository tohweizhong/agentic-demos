"""CLI entrypoint for Lumber Mill."""

from __future__ import annotations

import argparse
import json
import sys

from lumber_mill.auditor import DEFAULT_AUDIT_REGIONS, audit_projects
from lumber_mill.gcp_client import GcpRestClient
from lumber_mill.sql_builder import build_log_analytics_sql
from lumber_mill.stitcher import stitch_project_logs


def _print_audit_table(report_dict: dict) -> None:
    for proj in report_dict.get("projects", []):
        print(
            f"\n=== Project: {proj['project_id']} "
            f"(PASS={proj['pass_count']} WARN={proj['warn_count']} FAIL={proj['fail_count']} INFO={proj['info_count']} ERR={proj['error_count']}) ==="
        )
        for chk in proj.get("checks", []):
            print(f"  [{chk['status']:5s}] {chk['pillar']} | {chk['title']}")
            print(f"          Observed: {chk['observed']}")
            if chk["status"] in ("FAIL", "WARN", "ERROR"):
                print(f"          Fix:      {chk['recommendation']}")


def _print_stitch_timeline(result_dict: dict) -> None:
    summary = result_dict["summary"]
    print(
        f"\n=== Stitched Trace: project={summary['project_id']} trace={summary.get('trace_id') or 'window'} "
        f"events={summary['total_events']} broken_links={summary['broken_trace_links']} ==="
    )
    print(f"Streams seen: {', '.join(summary['streams_seen']) or 'none'}")
    if summary["identity_findings"]:
        print("Identities:  ", "; ".join(summary["identity_findings"]))
    for w in result_dict.get("warnings", []):
        print(f"Warning: {w}")
    for ev in result_dict.get("events", []):
        link_flag = " [BROKEN_TRACE_LINK]" if ev.get("broken_trace_link") else ""
        lat = f" ({ev['latency_ms']} ms)" if ev.get("latency_ms") is not None else ""
        print(f"  {ev['timestamp']} | {ev['stream']:14s} | {ev['component']}: {ev['summary']}{lat}{link_flag}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="lumber-mill",
        description="Lumber Mill: GEAP trace stitcher and multi-project telemetry auditor.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_audit = sub.add_parser("audit", help="Audit GEAP telemetry settings across one or more projects.")
    p_audit.add_argument("--projects", required=True, help="Comma-separated GCP project IDs.")
    p_audit.add_argument(
        "--regions",
        default=",".join(DEFAULT_AUDIT_REGIONS),
        help="Comma-separated regions to scan (default: asia-southeast1,us-central1).",
    )
    p_audit.add_argument("--json", action="store_true", help="Emit JSON instead of text.")

    p_stitch = sub.add_parser("stitch", help="Stitch a GEAP request timeline across 4 logging streams and Cloud Trace.")
    p_stitch.add_argument("--project", required=True, help="GCP project ID.")
    p_stitch.add_argument("--trace-id", default=None, help="Cloud Trace ID or full trace resource name.")
    p_stitch.add_argument("--correlation-id", default=None, help="Model Armor client_correlation_id.")
    p_stitch.add_argument("--agent-id", default=None, help="Reasoning Engine or Agent ID.")
    p_stitch.add_argument("--window-minutes", type=int, default=60, help="Lookback minutes when trace-id is omitted.")
    p_stitch.add_argument("--page-size", type=int, default=100, help="Max Cloud Logging entries to fetch.")
    p_stitch.add_argument("--json", action="store_true", help="Emit JSON instead of text.")

    p_sql = sub.add_parser("sql", help="Generate BigQuery Log Analytics SQL for GEAP trace stitching.")
    p_sql.add_argument("--project", required=True, help="GCP project ID.")
    p_sql.add_argument("--dataset-table", default="_Default._AllLogs", help="Log Analytics table path.")
    p_sql.add_argument("--trace-id", default=None, help="Optional trace ID.")
    p_sql.add_argument("--correlation-id", default=None, help="Optional Model Armor correlation ID.")
    p_sql.add_argument("--lookback-hours", type=int, default=24, help="Lookback hours.")

    p_serve = sub.add_parser("serve", help="Start the Lumber Mill FastAPI web UI and MCP endpoint.")
    p_serve.add_argument("--host", default="127.0.0.1", help="Bind host (default: 127.0.0.1).")
    p_serve.add_argument("--port", type=int, default=8766, help="Bind port (default: 8766).")

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.command == "sql":
        print(
            build_log_analytics_sql(
                project_id=args.project,
                dataset_table=args.dataset_table,
                trace_id=args.trace_id,
                correlation_id=args.correlation_id,
                lookback_hours=args.lookback_hours,
            )
        )
        return 0

    if args.command == "serve":
        import uvicorn

        uvicorn.run("lumber_mill.server:app", host=args.host, port=args.port, log_level="info")
        return 0

    client = GcpRestClient()
    if args.command == "audit":
        projects = [p.strip() for p in args.projects.split(",") if p.strip()]
        regions = [r.strip() for r in args.regions.split(",") if r.strip()]
        report = audit_projects(client, projects, regions=regions)
        data = report.model_dump()
        if args.json:
            print(json.dumps(data, indent=2))
        else:
            _print_audit_table(data)
        return 0

    if args.command == "stitch":
        res = stitch_project_logs(
            client,
            project_id=args.project,
            trace_id=args.trace_id,
            correlation_id=args.correlation_id,
            agent_id=args.agent_id,
            window_minutes=args.window_minutes,
            page_size=args.page_size,
        )
        data = res.model_dump()
        if args.json:
            print(json.dumps(data, indent=2))
        else:
            _print_stitch_timeline(data)
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
