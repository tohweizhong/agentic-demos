"""FastAPI web server and MCP JSON-RPC endpoint for Lumber Mill."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from lumber_mill import __version__
from lumber_mill.auditor import DEFAULT_AUDIT_REGIONS, audit_projects
from lumber_mill.gcp_client import GcpRestClient
from lumber_mill.sql_builder import build_log_analytics_sql
from lumber_mill.stitcher import stitch_project_logs

STATIC_DIR = Path(__file__).resolve().parent / "static"

app = FastAPI(
    title="Lumber Mill — GEAP Log Stitcher & Telemetry Auditor",
    version=__version__,
)


class StitchRequest(BaseModel):
    project_id: str = Field(..., min_length=1)
    trace_id: str | None = None
    correlation_id: str | None = None
    agent_id: str | None = None
    window_minutes: int = Field(default=60, ge=1, le=43200)
    page_size: int = Field(default=100, ge=1, le=500)


class AuditRequest(BaseModel):
    project_ids: list[str] = Field(..., min_length=1)
    regions: list[str] = Field(default_factory=lambda: list(DEFAULT_AUDIT_REGIONS))


class SqlRequest(BaseModel):
    project_id: str = Field(..., min_length=1)
    dataset_table: str = "_Default._AllLogs"
    trace_id: str | None = None
    correlation_id: str | None = None
    lookback_hours: int = Field(default=24, ge=1, le=720)


def get_client() -> GcpRestClient:
    """Factory hook for dependency injection in tests."""
    return GcpRestClient()


@app.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    """Serve the single-page Lumber Mill web console."""
    html_path = STATIC_DIR / "index.html"
    return HTMLResponse(content=html_path.read_text(encoding="utf-8"))


@app.get("/api/health")
def health() -> dict[str, str]:
    """Readiness probe for Cloud Run and local checks."""
    return {"status": "ok", "service": "lumber-mill", "version": __version__}


@app.post("/api/stitch")
def api_stitch(req: StitchRequest) -> dict[str, Any]:
    """Stitch one GEAP trace or time window across four Cloud Logging streams."""
    client = get_client()
    result = stitch_project_logs(
        client,
        project_id=req.project_id.strip(),
        trace_id=req.trace_id,
        correlation_id=req.correlation_id,
        agent_id=req.agent_id,
        window_minutes=req.window_minutes,
        page_size=req.page_size,
    )
    return result.model_dump()


@app.post("/api/audit")
def api_audit(req: AuditRequest) -> dict[str, Any]:
    """Run the GEAP multi-project telemetry auditor."""
    clean_projects = [p.strip() for p in req.project_ids if p.strip()]
    if not clean_projects:
        raise HTTPException(status_code=400, detail="Provide at least one project_id.")
    client = get_client()
    report = audit_projects(client, clean_projects, regions=req.regions)
    return report.model_dump()


@app.post("/api/sql")
def api_sql(req: SqlRequest) -> dict[str, str]:
    """Generate a BigQuery Log Analytics SQL query for GEAP correlation."""
    sql = build_log_analytics_sql(
        project_id=req.project_id.strip(),
        dataset_table=req.dataset_table.strip() or "_Default._AllLogs",
        trace_id=req.trace_id,
        correlation_id=req.correlation_id,
        lookback_hours=req.lookback_hours,
    )
    return {"sql": sql}


@app.post("/mcp")
def mcp_endpoint(payload: dict[str, Any]) -> dict[str, Any]:
    """Lightweight JSON-RPC 2.0 MCP endpoint for operations agents."""
    rpc_id = payload.get("id")
    method = payload.get("method")
    params = payload.get("params") or {}

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": rpc_id,
            "result": {
                "protocolVersion": "2024-11-05",
                "serverInfo": {"name": "lumber-mill", "version": __version__},
                "capabilities": {"tools": {}},
            },
        }

    if method == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": rpc_id,
            "result": {
                "tools": [
                    {
                        "name": "stitch_geap_trace",
                        "description": "Stitch Agent Engine, Agent Gateway, Model Armor, and Agent Identity logs for a project or trace_id.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "project_id": {"type": "string"},
                                "trace_id": {"type": "string"},
                                "window_minutes": {"type": "integer", "default": 60},
                            },
                            "required": ["project_id"],
                        },
                    },
                    {
                        "name": "audit_geap_telemetry",
                        "description": "Audit Data Access audit logs, Model Armor logging, TelemetryPolicy, and ADK OTel settings across projects.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "project_ids": {"type": "array", "items": {"type": "string"}},
                                "regions": {"type": "array", "items": {"type": "string"}},
                            },
                            "required": ["project_ids"],
                        },
                    },
                ]
            },
        }

    if method == "tools/call":
        name = params.get("name")
        args = params.get("arguments") or {}
        client = get_client()
        if name == "stitch_geap_trace":
            res = stitch_project_logs(
                client,
                project_id=str(args.get("project_id", "")),
                trace_id=args.get("trace_id"),
                window_minutes=int(args.get("window_minutes") or 60),
            )
            return {
                "jsonrpc": "2.0",
                "id": rpc_id,
                "result": {"content": [{"type": "text", "text": res.model_dump_json(indent=2)}]},
            }
        if name == "audit_geap_telemetry":
            res = audit_projects(
                client,
                project_ids=[str(p) for p in (args.get("project_ids") or [])],
                regions=args.get("regions"),
            )
            return {
                "jsonrpc": "2.0",
                "id": rpc_id,
                "result": {"content": [{"type": "text", "text": res.model_dump_json(indent=2)}]},
            }
        return {
            "jsonrpc": "2.0",
            "id": rpc_id,
            "error": {"code": -32601, "message": f"Unknown tool: {name}"},
        }

    return {
        "jsonrpc": "2.0",
        "id": rpc_id,
        "error": {"code": -32601, "message": f"Unsupported method: {method}"},
    }
