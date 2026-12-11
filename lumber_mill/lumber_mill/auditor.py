"""GEAP multi-project telemetry auditor across four required GCP settings plus Log Analytics."""

from __future__ import annotations

import datetime
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from lumber_mill.gcp_client import GcpApiError, GcpRestClient
from lumber_mill.models import (
    AuditCheck,
    AuditStatus,
    MultiProjectAuditReport,
    ProjectAuditReport,
)

DEFAULT_AUDIT_REGIONS = ("asia-southeast1", "us-central1")
MODEL_ARMOR_EXTRA_LOCATIONS = ("us", "eu")
REQUIRED_DATA_ACCESS_SERVICES = (
    "aiplatform.googleapis.com",
    "modelarmor.googleapis.com",
    "networkservices.googleapis.com",
    "iap.googleapis.com",
)


def evaluate_audit_configs(
    project_id: str,
    audit_configs: list[dict[str, Any]],
) -> AuditCheck:
    """Evaluate IAM Data Access audit config coverage for GEAP services."""
    covered_types: dict[str, set[str]] = {}
    for cfg in audit_configs:
        svc = str(cfg.get("service") or "")
        types = {
            str(entry.get("logType") or "")
            for entry in (cfg.get("auditLogConfigs") or [])
            if entry.get("logType")
        }
        covered_types[svc] = types

    all_types = covered_types.get("allServices", set())
    if {"DATA_READ", "DATA_WRITE"}.issubset(all_types):
        return AuditCheck(
            pillar="1. Data Access Audit Logs",
            check_id="iam_audit_configs",
            title="IAM Data Access audit logs for GEAP APIs",
            status="PASS",
            observed="allServices has DATA_READ and DATA_WRITE enabled.",
            recommendation="Keep allServices audit logging active or scope explicitly to GEAP APIs.",
        )

    missing: list[str] = []
    partial: list[str] = []
    for svc in REQUIRED_DATA_ACCESS_SERVICES:
        svc_types = covered_types.get(svc, set()) | all_types
        if not svc_types:
            missing.append(svc)
        elif not {"DATA_READ", "DATA_WRITE"}.issubset(svc_types):
            partial.append(f"{svc} ({', '.join(sorted(svc_types))})")

    if not missing and not partial:
        return AuditCheck(
            pillar="1. Data Access Audit Logs",
            check_id="iam_audit_configs",
            title="IAM Data Access audit logs for GEAP APIs",
            status="PASS",
            observed="All four GEAP services have DATA_READ and DATA_WRITE enabled.",
            recommendation="No change needed.",
        )

    status: AuditStatus = "FAIL" if missing else "WARN"
    obs_parts = []
    if missing:
        obs_parts.append(f"Missing: {', '.join(missing)}")
    if partial:
        obs_parts.append(f"Partial: {', '.join(partial)}")

    tf_blocks = "\n\n".join(
        f'''resource "google_project_iam_audit_config" "{svc.split('.')[0]}" {{
  project = "{project_id}"
  service = "{svc}"
  audit_log_config {{ log_type = "DATA_READ" }}
  audit_log_config {{ log_type = "DATA_WRITE" }}
}}'''
        for svc in (missing or list(REQUIRED_DATA_ACCESS_SERVICES))
    )
    gcloud_fix = (
        f"# Export IAM policy, add auditConfigs for {', '.join(missing or REQUIRED_DATA_ACCESS_SERVICES)}, then apply:\n"
        f"gcloud projects get-iam-policy {project_id} --format=json > policy.json\n"
        f"gcloud projects set-iam-policy {project_id} policy.json"
    )
    return AuditCheck(
        pillar="1. Data Access Audit Logs",
        check_id="iam_audit_configs",
        title="IAM Data Access audit logs for GEAP APIs",
        status=status,
        observed="; ".join(obs_parts),
        recommendation="Enable DATA_READ and DATA_WRITE audit logs for aiplatform, modelarmor, networkservices, and iap.",
        gcloud_fix=gcloud_fix,
        terraform_fix=tf_blocks,
    )


def evaluate_model_armor_logging(
    project_id: str,
    floor_setting: dict[str, Any],
    templates: list[dict[str, Any]],
) -> list[AuditCheck]:
    """Evaluate Model Armor Floor Settings and regional templates logging flags."""
    checks: list[AuditCheck] = []

    ai_logging = bool((floor_setting.get("aiPlatformFloorSetting") or {}).get("enableCloudLogging"))
    mcp_logging = bool((floor_setting.get("googleMcpServerFloorSetting") or {}).get("enableCloudLogging"))
    has_floor_filters = bool(floor_setting.get("filterConfig"))

    if ai_logging and mcp_logging:
        floor_status: AuditStatus = "PASS"
    elif has_floor_filters:
        floor_status = "FAIL" if not ai_logging else "WARN"
    else:
        floor_status = "INFO"

    checks.append(
        AuditCheck(
            pillar="2. Model Armor Logging",
            check_id="model_armor_floor_setting",
            title="Model Armor Floor Settings Cloud Logging",
            status=floor_status,
            observed=(
                f"filterConfig={'configured' if has_floor_filters else 'empty'}; "
                f"aiPlatformFloorSetting.enableCloudLogging={ai_logging}; "
                f"googleMcpServerFloorSetting.enableCloudLogging={mcp_logging}"
            ),
            recommendation="Enable enableCloudLogging for both Agent Platform and Google MCP servers when floor settings are active.",
            gcloud_fix=(
                f"gcloud model-armor floorsettings update \\\n"
                f"  --full-uri='projects/{project_id}/locations/global/floorSetting' \\\n"
                f"  --enable-vertex-ai-cloud-logging \\\n"
                f"  --enable-google-mcp-server-cloud-logging"
            ),
            terraform_fix="",
        )
    )

    if not templates:
        checks.append(
            AuditCheck(
                pillar="2. Model Armor Logging",
                check_id="model_armor_templates",
                title="Model Armor template logSanitizeOperations",
                status="INFO",
                observed="No Model Armor templates found in checked regions.",
                recommendation="If Model Armor templates are created later, enable templateMetadata.logSanitizeOperations in non-prod or sink-protected environments.",
            )
        )
        return checks

    for tpl in templates:
        name = str(tpl.get("name") or "unknown")
        parts = name.split("/")
        loc = parts[3] if len(parts) >= 6 else "global"
        tpl_id = parts[-1]
        meta = tpl.get("templateMetadata") or {}
        log_ops = bool(meta.get("logSanitizeOperations"))
        enforcement = str(meta.get("enforcementType") or "INSPECT_AND_BLOCK")

        if log_ops:
            t_status: AuditStatus = "PASS"
            rec = "Sanitize operation logging is active."
        elif enforcement == "INSPECT_ONLY":
            t_status = "FAIL"
            rec = "INSPECT_ONLY templates omit synchronous filterMatches from API responses. Enable logSanitizeOperations to observe matches in Cloud Logging."
        else:
            t_status = "WARN"
            rec = "Enable logSanitizeOperations when payload audit visibility is needed (route logs to a regionalized or access-controlled sink)."

        gcloud_fix = ""
        tf_fix = ""
        if not log_ops:
            gcloud_fix = (
                f"curl -X PATCH \\\n"
                f"  -H \"Authorization: Bearer $(gcloud auth print-access-token)\" \\\n"
                f"  -H \"Content-Type: application/json\" \\\n"
                f"  -d '{{\"templateMetadata\": {{\"logSanitizeOperations\": true}}}}' \\\n"
                f"  \"https://modelarmor.{loc}.rep.googleapis.com/v1/{name}?updateMask=templateMetadata.logSanitizeOperations\""
            )
            tf_fix = (
                f'resource "google_model_armor_template" "{tpl_id.replace("-", "_")}" {{\n'
                f"  template_metadata {{\n"
                f"    enforcement_type        = \"{enforcement}\"\n"
                f"    log_sanitize_operations = true\n"
                f"  }}\n"
                f"}}"
            )

        checks.append(
            AuditCheck(
                pillar="2. Model Armor Logging",
                check_id=f"model_armor_template_{loc}_{tpl_id}",
                title=f"Template {loc}/{tpl_id} sanitize logging",
                status=t_status,
                observed=f"enforcementType={enforcement}, logSanitizeOperations={log_ops}",
                recommendation=rec,
                gcloud_fix=gcloud_fix,
                terraform_fix=tf_fix,
            )
        )

    return checks


def evaluate_gateway_tracing(
    project_id: str,
    gateways: list[dict[str, Any]],
    policies: list[dict[str, Any]],
    iam_bindings: list[dict[str, Any]],
    enabled_apis: set[str],
) -> list[AuditCheck]:
    """Evaluate Agent Gateway TelemetryPolicy parentBasedSampling, APIs, and Cloud Trace IAM."""
    checks: list[AuditCheck] = []

    has_trace_api = "cloudtrace.googleapis.com" in enabled_apis
    has_telemetry_api = "telemetry.googleapis.com" in enabled_apis
    trace_agents = [
        b.get("members", [])
        for b in iam_bindings
        if b.get("role") == "roles/cloudtrace.agent"
    ]
    trace_agent_members = sorted({m for sub in trace_agents for m in sub})

    if not gateways:
        checks.append(
            AuditCheck(
                pillar="3. Agent Gateway Tracing",
                check_id="gateway_telemetry_policy",
                title="Agent Gateway TelemetryPolicy and Cloud Trace",
                status="INFO",
                observed=(
                    f"No Agent Gateways found in checked regions. "
                    f"cloudtrace.googleapis.com={'enabled' if has_trace_api else 'disabled'}; "
                    f"roles/cloudtrace.agent members={len(trace_agent_members)}"
                ),
                recommendation="Attach a TelemetryPolicy with parentBasedSampling.enabled=true when deploying an Agent Gateway.",
            )
        )
        return checks

    if not has_trace_api or not trace_agent_members:
        checks.append(
            AuditCheck(
                pillar="3. Agent Gateway Tracing",
                check_id="cloudtrace_prereqs",
                title="Cloud Trace API and roles/cloudtrace.agent IAM",
                status="FAIL" if not has_trace_api else "WARN",
                observed=(
                    f"cloudtrace.googleapis.com={'enabled' if has_trace_api else 'disabled'}; "
                    f"telemetry.googleapis.com={'enabled' if has_telemetry_api else 'disabled'}; "
                    f"roles/cloudtrace.agent members={trace_agent_members or ['none']}"
                ),
                recommendation="Enable cloudtrace.googleapis.com and telemetry.googleapis.com, and grant roles/cloudtrace.agent to agent and gateway service accounts.",
                gcloud_fix=(
                    f"gcloud services enable cloudtrace.googleapis.com telemetry.googleapis.com --project={project_id}\n"
                    f"gcloud projects add-iam-policy-binding {project_id} \\\n"
                    f"  --member=\"serviceAccount:<AGENT_OR_GATEWAY_SA>\" \\\n"
                    f"  --role=\"roles/cloudtrace.agent\""
                ),
                terraform_fix=(
                    f'resource "google_project_iam_member" "cloudtrace_agent" {{\n'
                    f'  project = "{project_id}"\n'
                    f'  role    = "roles/cloudtrace.agent"\n'
                    f'  member  = "serviceAccount:<AGENT_OR_GATEWAY_SA>"\n'
                    f"}}"
                ),
            )
        )

    # Map targeted gateway resource names to policies.
    target_map: dict[str, list[dict[str, Any]]] = {}
    for pol in policies:
        targets = (pol.get("telemetryTarget") or {}).get("resources") or []
        for t in targets:
            norm = str(t).lstrip("/")
            if norm.startswith("networkservices.googleapis.com/"):
                norm = norm[len("networkservices.googleapis.com/") :]
            target_map.setdefault(norm, []).append(pol)

    for gw in gateways:
        gw_name = str(gw.get("name") or "")
        parts = gw_name.split("/")
        loc = parts[3] if len(parts) >= 6 else "us-central1"
        short_name = parts[-1]
        matched_pols = target_map.get(gw_name, [])

        if not matched_pols:
            checks.append(
                AuditCheck(
                    pillar="3. Agent Gateway Tracing",
                    check_id=f"telemetry_policy_{loc}_{short_name}",
                    title=f"TelemetryPolicy for {loc}/{short_name}",
                    status="FAIL",
                    observed="No TelemetryPolicy targets this Agent Gateway.",
                    recommendation="Create and import a TelemetryPolicy with parentBasedSampling.enabled=true.",
                    gcloud_fix=(
                        f"cat <<'EOF' > tracing-policy.yaml\n"
                        f"name: \"projects/{project_id}/locations/{loc}/telemetryPolicies/{short_name}-tracing\"\n"
                        f"telemetryTarget:\n"
                        f"  resources:\n"
                        f"    - \"//networkservices.googleapis.com/{gw_name}\"\n"
                        f"displayName: \"Tracing policy for {short_name}\"\n"
                        f"tracingConfiguration:\n"
                        f"  samplingRate: 0.1\n"
                        f"  parentBasedSampling:\n"
                        f"    enabled: true\n"
                        f"    samplingRate: 1.0\n"
                        f"EOF\n"
                        f"gcloud beta network-services telemetry-policies import {short_name}-tracing \\\n"
                        f"  --source=tracing-policy.yaml --location={loc} --project={project_id}"
                    ),
                )
            )
            continue

        pbs_ok = False
        pol_summary: list[str] = []
        for pol in matched_pols:
            tc = pol.get("tracingConfiguration") or {}
            pbs = tc.get("parentBasedSampling") or {}
            enabled = bool(pbs.get("enabled"))
            rate = tc.get("samplingRate")
            pol_summary.append(f"{pol.get('name', '').split('/')[-1]}(samplingRate={rate}, parentBased={enabled})")
            if enabled:
                pbs_ok = True

        checks.append(
            AuditCheck(
                pillar="3. Agent Gateway Tracing",
                check_id=f"telemetry_policy_{loc}_{short_name}",
                title=f"TelemetryPolicy for {loc}/{short_name}",
                status="PASS" if pbs_ok else "FAIL",
                observed="; ".join(pol_summary),
                recommendation=(
                    "Parent-based sampling is enabled."
                    if pbs_ok
                    else "Set tracingConfiguration.parentBasedSampling.enabled=true so gateway spans join upstream traceparent spans."
                ),
            )
        )

    return checks


def evaluate_adk_payload_capture(
    project_id: str,
    engines: list[dict[str, Any]],
) -> list[AuditCheck]:
    """Evaluate Reasoning Engine OpenTelemetry and ADK payload capture env vars."""
    if not engines:
        return [
            AuditCheck(
                pillar="4. ADK Payload Capture",
                check_id="adk_engines",
                title="Vertex AI Agent Engine telemetry env vars",
                status="INFO",
                observed="No Reasoning Engines found in checked regions.",
                recommendation="Deploy ADK agents with GOOGLE_CLOUD_AGENT_ENGINE_ENABLE_TELEMETRY=true and OTEL_SEMCONV_STABILITY_OPT_IN=gen_ai_latest_experimental.",
            )
        ]

    checks: list[AuditCheck] = []
    for eng in engines:
        full_name = str(eng.get("name") or "")
        parts = full_name.split("/")
        loc = parts[3] if len(parts) >= 6 else "unknown"
        eng_id = parts[-1]
        display = str(eng.get("displayName") or eng_id)
        spec = eng.get("spec") or {}
        id_type = spec.get("identityType") or "NONE"
        env_list = (spec.get("deploymentSpec") or {}).get("env") or []
        envs = {str(e.get("name")): str(e.get("value")) for e in env_list if e.get("name")}

        enable_tel = envs.get("GOOGLE_CLOUD_AGENT_ENGINE_ENABLE_TELEMETRY", "")
        semconv = envs.get("OTEL_SEMCONV_STABILITY_OPT_IN", "")
        capture = envs.get("OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT", "")
        span_cap = envs.get("ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS", "")

        observed = (
            f"identityType={id_type}, ENABLE_TELEMETRY={enable_tel or 'unset'}, "
            f"SEMCONV={semconv or 'unset'}, CAPTURE_CONTENT={capture or 'unset'}, "
            f"CAPTURE_IN_SPANS={span_cap or 'unset'}"
        )

        # Detect the documented invalid combo: gen_ai_latest_experimental + "true"
        if semconv == "gen_ai_latest_experimental" and capture.lower() == "true":
            status: AuditStatus = "FAIL"
            rec = (
                "Invalid OTel config: OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT='true' "
                "breaks log/trace collection with gen_ai_latest_experimental. Change it to 'EVENT_ONLY' "
                "and set ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS='false'."
            )
        elif enable_tel.lower() in ("", "false", "unspecified"):
            status = "FAIL"
            rec = "Enable GOOGLE_CLOUD_AGENT_ENGINE_ENABLE_TELEMETRY='true' and OTEL_SEMCONV_STABILITY_OPT_IN='gen_ai_latest_experimental'."
        elif capture.upper() == "NO_CONTENT" or not capture:
            status = "INFO"
            rec = "Base telemetry is active without message payloads (privacy-safe default). Set OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT='EVENT_ONLY' if policy permits prompt/response logging."
        elif capture.lower() == "true" and semconv != "gen_ai_latest_experimental":
            status = "WARN"
            rec = "Legacy capture flag 'true' detected without gen_ai_latest_experimental. Upgrade to OTEL_SEMCONV_STABILITY_OPT_IN='gen_ai_latest_experimental', CAPTURE_MESSAGE_CONTENT='EVENT_ONLY', and ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS='false'."
        elif capture == "EVENT_ONLY":
            status = "PASS"
            rec = "Recommended ADK OpenTelemetry payload capture configuration is active."
        else:
            status = "WARN"
            rec = f"Review OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT='{capture}'; recommended value is 'EVENT_ONLY' or 'NO_CONTENT'."

        tf_fix = ""
        if status in ("FAIL", "WARN"):
            tf_fix = (
                "env {\n"
                '  GOOGLE_CLOUD_AGENT_ENGINE_ENABLE_TELEMETRY      = "true"\n'
                '  OTEL_SEMCONV_STABILITY_OPT_IN                   = "gen_ai_latest_experimental"\n'
                '  OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT = "EVENT_ONLY"\n'
                '  ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS            = "false"\n'
                "}"
            )

        checks.append(
            AuditCheck(
                pillar="4. ADK Payload Capture",
                check_id=f"adk_{loc}_{eng_id}",
                title=f"ADK Agent {display} ({loc})",
                status=status,
                observed=observed,
                recommendation=rec,
                terraform_fix=tf_fix,
            )
        )

    return checks


def evaluate_log_analytics_buckets(
    project_id: str,
    buckets: list[dict[str, Any]],
    links_by_bucket: dict[str, list[dict[str, Any]]],
) -> AuditCheck:
    """Advisory check for Cloud Logging Log Analytics and linked BigQuery datasets."""
    relevant = [
        b
        for b in buckets
        if str(b.get("name") or "").endswith("/_Default")
        or "agent-audit" in str(b.get("name") or "")
    ]
    if not relevant:
        return AuditCheck(
            pillar="5. Log Analytics (SQL)",
            check_id="log_analytics_buckets",
            title="Log Analytics and BigQuery linked datasets",
            status="INFO",
            observed="No _Default or agent-audit logging buckets returned.",
            recommendation="Enable Log Analytics and create a linked BigQuery dataset for fast SQL joins.",
        )

    analytics_on = [b["name"] for b in relevant if b.get("analyticsEnabled") is True]
    linked_bq = [
        f"{bname.split('/')[-1]}->{lnk.get('bigqueryDataset', {}).get('datasetId', '')}"
        for bname, links in links_by_bucket.items()
        for lnk in links
    ]
    if analytics_on and linked_bq:
        status: AuditStatus = "PASS"
        rec = "Log Analytics and linked BigQuery dataset are ready for SQL joins."
    elif analytics_on:
        status = "INFO"
        rec = "Log Analytics is enabled; add a BigQuery link on the bucket if external SQL tools need query access."
    else:
        status = "INFO"
        rec = "Log Analytics is not enabled on _Default/audit buckets; Lumber Mill uses Cloud Logging entries:list fallback."

    return AuditCheck(
        pillar="5. Log Analytics (SQL)",
        check_id="log_analytics_buckets",
        title="Log Analytics and BigQuery linked datasets",
        status=status,
        observed=(
            f"buckets={[b['name'].split('/')[-1] for b in relevant]}, "
            f"analyticsEnabled={[n.split('/')[-1] for n in analytics_on]}, "
            f"bqLinks={linked_bq or ['none']}"
        ),
        recommendation=rec,
        gcloud_fix=(
            f"gcloud logging buckets update _Default --location=global --enable-analytics --project={project_id}"
        )
        if not analytics_on
        else "",
    )


def audit_project(
    client: GcpRestClient,
    project_id: str,
    *,
    regions: list[str] | None = None,
) -> ProjectAuditReport:
    """Run all telemetry audit checks against one Google Cloud project."""
    check_regions = list(dict.fromkeys(regions or list(DEFAULT_AUDIT_REGIONS)))
    checks: list[AuditCheck] = []

    # 1. IAM Policy + Data Access Audit Configs
    iam_policy: dict[str, Any] = {}
    try:
        iam_policy = client.post_json(
            f"https://cloudresourcemanager.googleapis.com/v1/projects/{project_id}:getIamPolicy",
            json_body={},
        )
        checks.append(evaluate_audit_configs(project_id, iam_policy.get("auditConfigs") or []))
    except GcpApiError as exc:
        checks.append(
            AuditCheck(
                pillar="1. Data Access Audit Logs",
                check_id="iam_audit_configs",
                title="IAM Data Access audit logs for GEAP APIs",
                status="ERROR",
                observed=f"Failed to read IAM policy: {exc}",
                recommendation="Grant roles/iam.securityReviewer or roles/viewer to inspect IAM auditConfigs.",
            )
        )

    # 2. Model Armor Floor Settings + Regional Templates
    floor_setting: dict[str, Any] = {}
    templates: list[dict[str, Any]] = []
    ma_errors: list[str] = []
    try:
        floor_setting = client.get_json(
            f"https://modelarmor.googleapis.com/v1/projects/{project_id}/locations/global/floorSetting",
            allow_404=True,
        )
    except GcpApiError as exc:
        ma_errors.append(f"floorSetting: {exc}")

    ma_locs = list(dict.fromkeys([*check_regions, *MODEL_ARMOR_EXTRA_LOCATIONS]))
    for loc in ma_locs:
        try:
            resp = client.get_json(
                f"https://modelarmor.{loc}.rep.googleapis.com/v1/projects/{project_id}/locations/{loc}/templates",
                allow_404=True,
            )
            templates.extend(resp.get("templates") or [])
        except GcpApiError:
            # Skip locations where Model Armor is not enabled or unsupported.
            continue

    if ma_errors and not floor_setting and not templates:
        checks.append(
            AuditCheck(
                pillar="2. Model Armor Logging",
                check_id="model_armor_access",
                title="Model Armor logging check",
                status="ERROR",
                observed="; ".join(ma_errors),
                recommendation="Enable modelarmor.googleapis.com and grant roles/modelarmor.viewer.",
            )
        )
    else:
        checks.extend(evaluate_model_armor_logging(project_id, floor_setting, templates))

    # 3. Enabled APIs + Agent Gateways + TelemetryPolicies
    enabled_apis: set[str] = set()
    try:
        svc_resp = client.get_json(
            f"https://serviceusage.googleapis.com/v1/projects/{project_id}/services",
            params={"filter": "state:ENABLED", "pageSize": 200},
        )
        for svc in svc_resp.get("services") or []:
            cfg_name = (svc.get("config") or {}).get("name")
            if cfg_name:
                enabled_apis.add(str(cfg_name))
    except GcpApiError:
        pass

    gateways: list[dict[str, Any]] = []
    policies: list[dict[str, Any]] = []
    for loc in check_regions:
        for ver in ("v1beta1", "v1alpha1", "v1"):
            try:
                gw_resp = client.get_json(
                    f"https://networkservices.googleapis.com/{ver}/projects/{project_id}/locations/{loc}/agentGateways",
                    allow_404=True,
                )
                if gw_resp.get("agentGateways"):
                    gateways.extend(gw_resp["agentGateways"])
                break
            except GcpApiError:
                continue

        for ver in ("v1alpha1", "v1beta1", "v1"):
            try:
                tp_resp = client.get_json(
                    f"https://networkservices.googleapis.com/{ver}/projects/{project_id}/locations/{loc}/telemetryPolicies",
                    allow_404=True,
                )
                if tp_resp.get("telemetryPolicies"):
                    policies.extend(tp_resp["telemetryPolicies"])
                break
            except GcpApiError:
                continue

    checks.extend(
        evaluate_gateway_tracing(
            project_id,
            gateways,
            policies,
            iam_policy.get("bindings") or [],
            enabled_apis,
        )
    )

    # 4. Reasoning Engines / ADK OTel env vars
    engines: list[dict[str, Any]] = []
    for loc in check_regions:
        try:
            re_resp = client.get_json(
                f"https://{loc}-aiplatform.googleapis.com/v1beta1/projects/{project_id}/locations/{loc}/reasoningEngines",
                allow_404=True,
            )
            engines.extend(re_resp.get("reasoningEngines") or [])
        except GcpApiError:
            continue
    checks.extend(evaluate_adk_payload_capture(project_id, engines))

    # 5. Logging buckets and BigQuery links
    try:
        b_resp = client.get_json(
            f"https://logging.googleapis.com/v2/projects/{project_id}/locations/-/buckets"
        )
        buckets = b_resp.get("buckets") or []
        links_by_bucket: dict[str, list[dict[str, Any]]] = {}
        for bkt in buckets:
            bname = str(bkt.get("name") or "")
            if bname.endswith("/_Default") or "agent-audit" in bname:
                try:
                    l_resp = client.get_json(f"https://logging.googleapis.com/v2/{bname}/links")
                    links_by_bucket[bname] = l_resp.get("links") or []
                except GcpApiError:
                    links_by_bucket[bname] = []
        checks.append(evaluate_log_analytics_buckets(project_id, buckets, links_by_bucket))
    except GcpApiError as exc:
        checks.append(
            AuditCheck(
                pillar="5. Log Analytics (SQL)",
                check_id="log_analytics_buckets",
                title="Log Analytics and BigQuery linked datasets",
                status="ERROR",
                observed=f"Failed to read logging buckets: {exc}",
                recommendation="Grant roles/logging.viewer.",
            )
        )

    counts = {s: sum(1 for c in checks if c.status == s) for s in ("PASS", "WARN", "FAIL", "INFO", "ERROR")}
    return ProjectAuditReport(
        project_id=project_id,
        regions_checked=check_regions,
        checks=checks,
        pass_count=counts["PASS"],
        warn_count=counts["WARN"],
        fail_count=counts["FAIL"],
        info_count=counts["INFO"],
        error_count=counts["ERROR"],
    )


def audit_projects(
    client: GcpRestClient,
    project_ids: list[str],
    *,
    regions: list[str] | None = None,
) -> MultiProjectAuditReport:
    """Audit multiple spoke projects in parallel and aggregate the results."""
    now_utc = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    clean_ids = [pid.strip() for pid in project_ids if pid.strip()]
    if len(clean_ids) <= 1:
        reports = [audit_project(client, pid, regions=regions) for pid in clean_ids]
    else:
        with ThreadPoolExecutor(max_workers=min(4, len(clean_ids))) as pool:
            reports = list(pool.map(lambda pid: audit_project(client, pid, regions=regions), clean_ids))
    return MultiProjectAuditReport(audited_at_utc=now_utc, projects=reports)
