"""Pydantic data models for Lumber Mill trace stitching and telemetry auditing."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

StreamCategory = Literal[
    "agent_engine",
    "agent_gateway",
    "model_armor",
    "agent_identity",
    "cloud_trace",
]

AuditStatus = Literal["PASS", "WARN", "FAIL", "INFO", "ERROR"]


class TimelineEvent(BaseModel):
    """Normalized event from a GEAP Cloud Logging stream or Cloud Trace span."""

    timestamp: str
    stream: StreamCategory
    component: str
    summary: str
    severity: str = "INFO"
    trace_id: str | None = None
    span_id: str | None = None
    parent_span_id: str | None = None
    latency_ms: float | None = None
    verdict: str | None = None
    enforcement_mode: str | None = None
    effective_identity: str | None = None
    identity_kind: str | None = None
    broken_trace_link: bool = False
    log_name: str | None = None
    resource_type: str | None = None
    details: dict[str, Any] = Field(default_factory=dict)


class TraceStitchSummary(BaseModel):
    """High-level summary of a stitched GEAP request timeline."""

    project_id: str
    trace_id: str | None = None
    correlation_id: str | None = None
    total_events: int = 0
    streams_seen: list[str] = Field(default_factory=list)
    broken_trace_links: int = 0
    identity_findings: list[str] = Field(default_factory=list)
    policy_verdicts: list[str] = Field(default_factory=list)
    model_armor_verdicts: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)


class TraceStitchResult(BaseModel):
    """Response payload for single-request GEAP trace stitching."""

    summary: TraceStitchSummary
    events: list[TimelineEvent] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    log_filter_used: str = ""
    log_analytics_sql: str = ""


class AuditCheck(BaseModel):
    """Result of one telemetry configuration check for a project."""

    pillar: str
    check_id: str
    title: str
    status: AuditStatus
    observed: str
    recommendation: str
    gcloud_fix: str = ""
    terraform_fix: str = ""


class ProjectAuditReport(BaseModel):
    """Telemetry audit report for a single Google Cloud project."""

    project_id: str
    regions_checked: list[str] = Field(default_factory=list)
    checks: list[AuditCheck] = Field(default_factory=list)
    pass_count: int = 0
    warn_count: int = 0
    fail_count: int = 0
    info_count: int = 0
    error_count: int = 0


class MultiProjectAuditReport(BaseModel):
    """Aggregated telemetry audit report across one or more spoke projects."""

    audited_at_utc: str
    projects: list[ProjectAuditReport] = Field(default_factory=list)
