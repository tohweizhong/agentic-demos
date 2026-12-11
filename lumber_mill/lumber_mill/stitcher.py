"""GEAP single-request trace stitcher across four Cloud Logging streams and Cloud Trace."""

from __future__ import annotations

import datetime
import os
import re
from typing import Any

from lumber_mill.gcp_client import GcpApiError, GcpRestClient
from lumber_mill.models import (
    StreamCategory,
    TimelineEvent,
    TraceStitchResult,
    TraceStitchSummary,
)
from lumber_mill.sql_builder import build_log_analytics_sql

DEFAULT_HOST_SA_PATTERNS = (
    "@developer.gserviceaccount.com",
    "@gcp-sa-aiplatform-re.iam.gserviceaccount.com",
    "@appspot.gserviceaccount.com",
)

TRACE_ID_RE = re.compile(r"^[0-9a-fA-F]{16,32}$")


def normalize_trace_id(raw: str | None) -> str | None:
    """Normalize a trace ID from either raw hex or projects/<id>/traces/<hex>."""
    if not raw:
        return None
    candidate = raw.strip().split("/")[-1].strip()
    return candidate or None


def parse_latency_ms(raw: Any) -> float | None:
    """Parse Cloud Logging duration strings such as '0.143721s' to milliseconds."""
    if raw is None:
        return None
    if isinstance(raw, (int, float)):
        return round(float(raw), 2)
    text = str(raw).strip()
    if text.endswith("s"):
        try:
            return round(float(text[:-1]) * 1000.0, 2)
        except ValueError:
            return None
    return None


def classify_identity(principal: str | None, delegation_info: list[dict[str, Any]] | None = None) -> tuple[str, str]:
    """Classify an observed principal into Agent Identity, delegated user, or host fallback."""
    if delegation_info:
        delegated_subjects = [
            str(d.get("firstPartyPrincipal", {}).get("principalEmail") or d.get("principalSubject") or "")
            for d in delegation_info
            if isinstance(d, dict)
        ]
        delegated_str = ", ".join(s for s in delegated_subjects if s)
        if principal and principal.startswith("spiffe://"):
            return f"{principal} (delegated: {delegated_str or 'chain'})", "delegated_agent_identity"
        if delegated_str:
            return f"{principal or 'unknown'} (delegated: {delegated_str})", "delegated_token"

    if not principal:
        return "unauthenticated / anonymous", "unauthenticated"
    if principal.startswith("spiffe://"):
        return principal, "autonomous_spiffe_id"
    if principal.startswith("principal://agents.global.") or principal.startswith("principalSet://agents.global."):
        return principal, "autonomous_agent_identity"
    if any(suffix in principal for suffix in DEFAULT_HOST_SA_PATTERNS):
        return principal, "host_service_account_fallback"
    if principal.endswith(".gserviceaccount.com"):
        return principal, "service_account"
    return principal, "user_or_federated_principal"


def build_logging_filter(
    *,
    project_id: str,
    trace_id: str | None = None,
    correlation_id: str | None = None,
    agent_id: str | None = None,
    window_minutes: int = 60,
    start_time: str | None = None,
    end_time: str | None = None,
    exclude_read_polling: bool = True,
) -> str:
    """Build a Cloud Logging filter covering all four GEAP telemetry streams."""
    stream_filter = (
        "("
        'logName:"aiplatform.googleapis.com%2Freasoning_engine" '
        'OR logName:"aiplatform.googleapis.com%2Ftask_activity" '
        'OR logName:"aiplatform.googleapis.com%2Fagent_activity" '
        'OR logName:"networkservices.googleapis.com%2Fgateway_requests" '
        'OR logName:"networkservices.googleapis.com%2Fagent_gateway" '
        'OR logName:"semantic-governance-policy" '
        'OR logName:"modelarmor.googleapis.com%2Fsanitize_operations" '
        'OR protoPayload.serviceName=("iap.googleapis.com" OR "modelarmor.googleapis.com" OR "sts.googleapis.com" OR "iamcredentials.googleapis.com" OR "aiplatform.googleapis.com") '
        'OR labels.is_agentic="true" '
        "OR jsonPayload.is_agentic=true"
        ")"
    )
    parts = [stream_filter]

    if start_time:
        parts.append(f'timestamp>="{start_time}"')
    else:
        since = (
            datetime.datetime.now(datetime.timezone.utc)
            - datetime.timedelta(minutes=max(1, window_minutes))
        ).strftime("%Y-%m-%dT%H:%M:%SZ")
        parts.append(f'timestamp>="{since}"')

    if end_time:
        parts.append(f'timestamp<="{end_time}"')

    clean_tid = normalize_trace_id(trace_id)
    if clean_tid and correlation_id:
        parts.append(
            f'(trace="projects/{project_id}/traces/{clean_tid}" OR labels."modelarmor.googleapis.com/client_correlation_id"="{correlation_id}")'
        )
    elif clean_tid:
        parts.append(f'trace="projects/{project_id}/traces/{clean_tid}"')
    elif correlation_id:
        parts.append(
            f'labels."modelarmor.googleapis.com/client_correlation_id"="{correlation_id}"'
        )

    if agent_id:
        parts.append(
            f'(resource.labels.reasoning_engine_id="{agent_id}" OR resource.labels.agent_id="{agent_id}")'
        )

    if exclude_read_polling and not clean_tid and not correlation_id:
        parts.append(
            'NOT protoPayload.methodName:("ListMetadataStores" OR "ListTemplates" OR "ListTunnelDestGroups" OR "GetFloorSetting")'
        )

    return " AND ".join(parts)


def normalize_log_entry(entry: dict[str, Any], *, expected_trace: str | None = None) -> TimelineEvent:
    """Convert one raw Cloud Logging LogEntry JSON dict into a TimelineEvent."""
    log_name = str(entry.get("logName") or "")
    resource = entry.get("resource") or {}
    resource_type = str(resource.get("type") or "")
    res_labels = resource.get("labels") or {}
    labels = entry.get("labels") or {}
    jp = entry.get("jsonPayload") or {}
    pp = entry.get("protoPayload") or {}
    http_req = entry.get("httpRequest") or {}
    timestamp = str(entry.get("timestamp") or entry.get("receiveTimestamp") or "")
    severity = str(entry.get("severity") or "INFO")
    trace_id = normalize_trace_id(entry.get("trace"))
    span_id = entry.get("spanId")
    broken_link = trace_id is None and (
        "gateway_requests" in log_name
        or "agent_gateway" in log_name
        or "sanitize_operations" in log_name
        or "task_activity" in log_name
    )
    if expected_trace and trace_id and trace_id != expected_trace:
        broken_link = True

    # Classify stream and extract domain fields.
    stream: StreamCategory
    component = resource_type or "cloud_logging"
    summary = ""
    verdict: str | None = None
    enforcement_mode: str | None = None
    effective_identity: str | None = None
    identity_kind: str | None = None
    latency_ms = parse_latency_ms(http_req.get("latency"))
    details: dict[str, Any] = {}

    if "sanitize_operations" in log_name or pp.get("serviceName") == "modelarmor.googleapis.com":
        stream = "model_armor"
        component = "Model Armor"
        if pp:
            method = str(pp.get("methodName") or "ModelArmor")
            auth_email = (pp.get("authenticationInfo") or {}).get("principalEmail")
            effective_identity, identity_kind = classify_identity(auth_email)
            status_msg = (pp.get("status") or {}).get("message")
            summary = f"Audit {method.split('.')[-1]}" + (f" ({status_msg})" if status_msg else "")
            details = {"methodName": method, "status": pp.get("status")}
        else:
            sr = jp.get("sanitizationResult") or {}
            verdict = str(sr.get("sanitizationVerdict") or sr.get("filterMatchState") or "UNKNOWN")
            op_type = str(jp.get("operationType") or labels.get("modelarmor.googleapis.com/operation_type") or "SANITIZE")
            tpl = res_labels.get("template_id") or "floor-setting"
            matched = _extract_model_armor_matches(sr.get("filterResults") or {})
            overridden = labels.get("modelarmor.googleapis.com/exclusion_rule_overridden_filters")
            if sr.get("filterMatchState") is None and sr.get("invocationResult") == "SUCCESS":
                enforcement_mode = "INSPECT_ONLY"
            elif "BLOCK" in verdict:
                enforcement_mode = "INSPECT_AND_BLOCK"
            summary = f"{op_type} on {tpl}: {verdict}"
            if matched:
                summary += f" [matches: {', '.join(matched)}]"
            details = {
                "template_id": tpl,
                "location": res_labels.get("location"),
                "matched_filters": matched,
                "client_name": labels.get("modelarmor.googleapis.com/client_name"),
                "correlation_id": labels.get("modelarmor.googleapis.com/client_correlation_id"),
                "exclusion_overridden": overridden,
                "reason": sr.get("sanitizationVerdictReason"),
            }

    elif "semantic-governance-policy" in log_name:
        stream = "agent_gateway"
        component = "Semantic Governance"
        verdict = str(jp.get("verdict") or "UNKNOWN")
        evals = jp.get("evaluations") or []
        summary = f"Semantic governance verdict: {verdict} ({len(evals)} evaluations)"
        details = {"evaluations": evals}

    elif "gateway_requests" in log_name or "agent_gateway" in log_name:
        stream = "agent_gateway"
        component = f"Agent Gateway ({res_labels.get('gateway_name', 'gateway')})"
        authz = jp.get("authzPolicyInfo") or {}
        agw = jp.get("agentGatewayInfo") or {}
        mcp = agw.get("mcpInfo") or {}
        verdict = str(authz.get("result") or "") or None
        if any("DRY_RUN" in str(p) for p in (authz.get("policies") or [])):
            enforcement_mode = "DRY_RUN"
        elif verdict:
            enforcement_mode = "ENFORCE"
        req_method = http_req.get("requestMethod") or "HTTP"
        req_url = http_req.get("requestUrl") or jp.get("tlsSniHostname") or ""
        status = http_req.get("status")
        mcp_desc = ""
        if mcp:
            mcp_desc = f" MCP {mcp.get('method', '')} {mcp.get('toolName') or mcp.get('parameter') or ''}".strip()
        summary = f"{req_method} {req_url} -> {status or '?'} (authz: {verdict or 'N/A'})"
        if mcp_desc:
            summary += f" [{mcp_desc}]"
        mtls = jp.get("mtls") or {}
        if mtls.get("clientCertSha256Fingerprint"):
            details["mtls_fingerprint"] = mtls["clientCertSha256Fingerprint"]
        details.update(
            {
                "gateway_name": res_labels.get("gateway_name"),
                "agent_registry_resource": agw.get("agentRegistryResource"),
                "mcp_info": mcp,
                "authz_policies": authz.get("policies"),
                "service_extensions": jp.get("serviceExtensionsInfo"),
                "http_status": status,
            }
        )

    elif pp.get("serviceName") == "iap.googleapis.com":
        stream = "agent_gateway"
        component = "IAP Authz"
        method = str(pp.get("methodName") or "")
        st = pp.get("status") or {}
        code = st.get("code", 0)
        verdict = "ALLOW" if code in (0, None) else "DENY"
        auth_info = pp.get("authenticationInfo") or {}
        principal = auth_info.get("principalSubject") or auth_info.get("principalEmail")
        effective_identity, identity_kind = classify_identity(
            principal, auth_info.get("serviceAccountDelegationInfo")
        )
        host = (pp.get("requestMetadata") or {}).get("requestAttributes", {}).get("host", "")
        summary = f"IAP {method.split('.')[-1]} {verdict} ({st.get('message') or 'OK'})" + (f" on {host}" if host else "")
        details = {"methodName": method, "status": st, "host": host}

    elif pp.get("serviceName") in ("sts.googleapis.com", "iamcredentials.googleapis.com") or (
        labels.get("is_agentic") == "true" and pp
    ) or jp.get("is_agentic") is True:
        stream = "agent_identity"
        svc = str(pp.get("serviceName") or "agent_identity")
        component = f"Agent Identity ({svc.split('.')[0]})"
        auth_info = pp.get("authenticationInfo") or {}
        principal = auth_info.get("principalSubject") or auth_info.get("principalEmail")
        effective_identity, identity_kind = classify_identity(
            principal, auth_info.get("serviceAccountDelegationInfo")
        )
        method = str(pp.get("methodName") or "IdentityEvent")
        st = pp.get("status") or {}
        verdict = "OK" if st.get("code", 0) in (0, None) else f"ERR:{st.get('code')}"
        summary = f"{method.split('.')[-1]} as {effective_identity} [{identity_kind}]"
        details = {"serviceName": svc, "methodName": method, "status": st}

    elif "reasoning_engine" in log_name or "task_activity" in log_name or "agent_activity" in log_name or pp.get("serviceName") == "aiplatform.googleapis.com":
        stream = "agent_engine"
        re_id = res_labels.get("reasoning_engine_id") or res_labels.get("agent_id") or "runtime"
        component = f"Agent Engine ({re_id})"
        if pp:
            method = str(pp.get("methodName") or "aiplatform")
            auth_info = pp.get("authenticationInfo") or {}
            principal = auth_info.get("principalSubject") or auth_info.get("principalEmail")
            effective_identity, identity_kind = classify_identity(
                principal, auth_info.get("serviceAccountDelegationInfo")
            )
            summary = f"Vertex AI audit {method.split('.')[-1]}"
            details = {"methodName": method, "status": pp.get("status")}
        else:
            msg = str(entry.get("textPayload") or jp.get("message") or jp.get("msg") or "")
            if not msg and jp:
                msg = ", ".join(f"{k}={v}" for k, v in list(jp.items())[:4])
            summary = msg[:220] or f"Log from {log_name.split('%2F')[-1]}"
            details = {"jsonPayload": jp} if jp else {}

    else:
        stream = "agent_identity"
        component = resource_type or "audit_log"
        summary = str(entry.get("textPayload") or pp.get("methodName") or log_name)[:200]

    return TimelineEvent(
        timestamp=timestamp,
        stream=stream,
        component=component,
        summary=summary,
        severity=severity,
        trace_id=trace_id,
        span_id=str(span_id) if span_id is not None else None,
        latency_ms=latency_ms,
        verdict=verdict,
        enforcement_mode=enforcement_mode,
        effective_identity=effective_identity,
        identity_kind=identity_kind,
        broken_trace_link=broken_link,
        log_name=log_name,
        resource_type=resource_type,
        details=details,
    )


def _extract_model_armor_matches(filter_results: dict[str, Any]) -> list[str]:
    """Extract matched filter names and confidence levels from Model Armor filterResults."""
    matches: list[str] = []
    for fname, fobj in filter_results.items():
        if not isinstance(fobj, dict):
            continue
        inner = next((v for v in fobj.values() if isinstance(v, dict)), None)
        if not inner:
            continue
        # Handle sdp inspectResult nesting or direct matchState
        target = inner.get("inspectResult") if isinstance(inner.get("inspectResult"), dict) else inner
        state = target.get("matchState")
        if state == "MATCH_FOUND":
            conf = target.get("confidenceLevel")
            matches.append(f"{fname}({conf})" if conf else fname)
        rai_types = inner.get("raiFilterTypeResults")
        if isinstance(rai_types, dict):
            for rname, rval in rai_types.items():
                if isinstance(rval, dict) and rval.get("matchState") == "MATCH_FOUND":
                    conf = rval.get("confidenceLevel")
                    matches.append(f"rai:{rname}({conf})" if conf else f"rai:{rname}")
    return matches


def normalize_trace_spans(trace_obj: dict[str, Any]) -> list[TimelineEvent]:
    """Convert Cloud Trace v1 spans into TimelineEvent objects and detect orphan roots."""
    trace_id = normalize_trace_id(trace_obj.get("traceId"))
    spans = trace_obj.get("spans") or []
    span_ids = {str(s.get("spanId")) for s in spans if s.get("spanId") is not None}
    root_count = 0
    events: list[TimelineEvent] = []

    for span in spans:
        sid = str(span.get("spanId") or "")
        pid = str(span.get("parentSpanId")) if span.get("parentSpanId") else None
        is_root = pid is None or pid not in span_ids
        if is_root:
            root_count += 1

    multiple_roots = root_count > 1

    for span in spans:
        sid = str(span.get("spanId") or "")
        pid = str(span.get("parentSpanId")) if span.get("parentSpanId") else None
        name = str(span.get("name") or "span")
        start = str(span.get("startTime") or "")
        end = str(span.get("endTime") or "")
        latency_ms = _span_duration_ms(start, end)
        labels = span.get("labels") or {}
        orphan_parent = bool(pid and pid not in span_ids)
        broken = orphan_parent or (multiple_roots and pid is None)
        events.append(
            TimelineEvent(
                timestamp=start,
                stream="cloud_trace",
                component="Cloud Trace",
                summary=f"Span {name}" + (" [broken parent link]" if broken else ""),
                severity="WARNING" if broken else "INFO",
                trace_id=trace_id,
                span_id=sid,
                parent_span_id=pid,
                latency_ms=latency_ms,
                broken_trace_link=broken,
                details={
                    "span_name": name,
                    "end_time": end,
                    "labels": labels,
                },
            )
        )
    return events


def _span_duration_ms(start: str, end: str) -> float | None:
    if not start or not end:
        return None
    try:
        t0 = datetime.datetime.fromisoformat(start.replace("Z", "+00:00"))
        t1 = datetime.datetime.fromisoformat(end.replace("Z", "+00:00"))
        return round((t1 - t0).total_seconds() * 1000.0, 2)
    except ValueError:
        return None


def stitch_entries_and_traces(
    *,
    project_id: str,
    entries: list[dict[str, Any]],
    traces: list[dict[str, Any]] | None = None,
    trace_id: str | None = None,
    correlation_id: str | None = None,
    log_filter_used: str = "",
    warnings: list[str] | None = None,
) -> TraceStitchResult:
    """Stitch raw Cloud Logging entries and Cloud Trace spans into one timeline."""
    clean_tid = normalize_trace_id(trace_id)
    events: list[TimelineEvent] = [
        normalize_log_entry(entry, expected_trace=clean_tid) for entry in entries
    ]
    for trace_obj in traces or []:
        events.extend(normalize_trace_spans(trace_obj))

    events.sort(key=lambda e: e.timestamp or "")

    streams_seen = sorted({e.stream for e in events})
    broken_count = sum(1 for e in events if e.broken_trace_link)
    identities = sorted(
        {
            f"{e.effective_identity} [{e.identity_kind}]"
            for e in events
            if e.effective_identity
        }
    )
    policy_verdicts = [
        f"{e.component}: {e.verdict}" + (f" ({e.enforcement_mode})" if e.enforcement_mode else "")
        for e in events
        if e.stream == "agent_gateway" and e.verdict
    ]
    ma_verdicts = [
        f"{e.component}: {e.verdict}" + (f" ({e.enforcement_mode})" if e.enforcement_mode else "")
        for e in events
        if e.stream == "model_armor" and e.verdict
    ]
    errors = [
        f"{e.component}: {e.summary}"
        for e in events
        if e.severity in ("ERROR", "CRITICAL", "ALERT", "EMERGENCY")
    ]

    summary = TraceStitchSummary(
        project_id=project_id,
        trace_id=clean_tid,
        correlation_id=correlation_id,
        total_events=len(events),
        streams_seen=streams_seen,
        broken_trace_links=broken_count,
        identity_findings=identities,
        policy_verdicts=policy_verdicts,
        model_armor_verdicts=ma_verdicts,
        errors=errors,
    )
    sql = build_log_analytics_sql(
        project_id=project_id,
        trace_id=clean_tid,
        correlation_id=correlation_id,
    )
    return TraceStitchResult(
        summary=summary,
        events=events,
        warnings=list(warnings or []),
        log_filter_used=log_filter_used,
        log_analytics_sql=sql,
    )


def stitch_project_logs(
    client: GcpRestClient,
    *,
    project_id: str,
    trace_id: str | None = None,
    correlation_id: str | None = None,
    agent_id: str | None = None,
    window_minutes: int = 60,
    start_time: str | None = None,
    end_time: str | None = None,
    page_size: int = 100,
) -> TraceStitchResult:
    """Query live Cloud Logging and Cloud Trace APIs and stitch the GEAP timeline."""
    clean_tid = normalize_trace_id(trace_id)
    log_filter = build_logging_filter(
        project_id=project_id,
        trace_id=clean_tid,
        correlation_id=correlation_id,
        agent_id=agent_id,
        window_minutes=window_minutes,
        start_time=start_time,
        end_time=end_time,
    )
    warnings: list[str] = []
    entries: list[dict[str, Any]] = []
    quota_proj = os.environ.get("LUMBER_MILL_QUOTA_PROJECT") or project_id
    try:
        resp = client.post_json(
            "https://logging.googleapis.com/v2/entries:list",
            json_body={
                "resourceNames": [f"projects/{project_id}"],
                "filter": log_filter,
                "orderBy": "timestamp desc",
                "pageSize": min(max(1, page_size), 500),
            },
            quota_project=quota_proj,
        )
        entries = list(resp.get("entries") or [])
    except TypeError:
        # Backward compatibility for simple test stubs without quota_project kwarg.
        try:
            resp = client.post_json(
                "https://logging.googleapis.com/v2/entries:list",
                json_body={
                    "resourceNames": [f"projects/{project_id}"],
                    "filter": log_filter,
                    "orderBy": "timestamp desc",
                    "pageSize": min(max(1, page_size), 500),
                },
            )
            entries = list(resp.get("entries") or [])
        except GcpApiError as exc:
            warnings.append(f"Cloud Logging query failed: {exc}")
    except GcpApiError as exc:
        warnings.append(f"Cloud Logging query failed: {exc}")

    traces: list[dict[str, Any]] = []
    if clean_tid:
        try:
            trace_obj = client.get_json(
                f"https://cloudtrace.googleapis.com/v1/projects/{project_id}/traces/{clean_tid}",
                allow_404=True,
            )
            if trace_obj:
                traces.append(trace_obj)
        except GcpApiError as exc:
            warnings.append(f"Cloud Trace lookup failed: {exc}")
    else:
        # Also sample recent traces when querying by time window.
        try:
            trace_list = client.get_json(
                f"https://cloudtrace.googleapis.com/v1/projects/{project_id}/traces",
                params={"pageSize": 5},
            )
            traces.extend(trace_list.get("traces") or [])
        except GcpApiError as exc:
            warnings.append(f"Cloud Trace list skipped: {exc}")

    return stitch_entries_and_traces(
        project_id=project_id,
        entries=entries,
        traces=traces,
        trace_id=clean_tid,
        correlation_id=correlation_id,
        log_filter_used=log_filter,
        warnings=warnings,
    )
