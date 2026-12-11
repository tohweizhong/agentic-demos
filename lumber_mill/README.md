# Lumber Mill (`mill`): GEAP Log Stitcher and Telemetry Auditor

Customer-facing Cloud Run service and CLI for platform teams running the Gemini Enterprise Agent Platform (GEAP) on Google Cloud.

## Capabilities

1. **Single-Request Trace Stitcher (`stitch`)**
   - Queries four verified Cloud Logging streams plus Cloud Trace v1 spans:
     - **Agent Engine**: `reasoning_engine_stdout`, `reasoning_engine_stderr`, `reasoning_engine_build`, `task_activity`, `agent_activity`, and Cloud Trace spans (`invoke_agent`, `execute_tool`, `generate_content`).
     - **Agent Gateway**: `gateway_requests`, `agent_gateway_requests`, `semantic-governance-policy`, and IAP `AuthorizeUser` Data Access audit logs.
     - **Model Armor**: `sanitize_operations` (`SanitizeOperationLogEntry`) and `SanitizeUserPrompt` / `SanitizeModelResponse` Data Access audit logs.
     - **Agent Identity**: `sts.googleapis.com`, `iamcredentials.googleapis.com`, `labels.is_agentic="true"`, and `serviceAccountDelegationInfo`.
   - Classifies effective identity (`spiffe://`, `principal://agents.global...`, delegated tokens, or host service account fallback) and flags missing `trace` fields or orphan trace spans.

2. **Multi-Project Telemetry Auditor (`audit`)**
   - Audits spoke projects across five checks and emits `gcloud` and Terraform remediation snippets:
     - Data Access audit logs (`aiplatform`, `modelarmor`, `networkservices`, `iap`)
     - Model Armor Floor Settings (`enableCloudLogging`) and regional templates (`logSanitizeOperations`, flagging `INSPECT_ONLY` blind spots)
     - Agent Gateway `TelemetryPolicy` (`parentBasedSampling.enabled`), `cloudtrace.googleapis.com` / `telemetry.googleapis.com`, and `roles/cloudtrace.agent`
     - Vertex AI Agent Engine OpenTelemetry env vars (flagging invalid `gen_ai_latest_experimental` + `CAPTURE_MESSAGE_CONTENT=true` combinations)
     - Cloud Logging Log Analytics enablement and linked BigQuery datasets

3. **BigQuery Log Analytics SQL Generator (`sql`) & MCP Endpoint (`/mcp`)**
   - Generates Standard SQL queries joining `_Default._AllLogs` across all four GEAP streams.
   - Exposes `/api/audit`, `/api/stitch`, `/api/sql`, `/api/health`, and a JSON-RPC 2.0 `/mcp` endpoint (`stitch_geap_trace`, `audit_geap_telemetry`).

## Local Usage

```bash
pip install -r requirements.txt

# Audit spoke projects
python3 -m lumber_mill.cli audit --projects spoke-dev-project,spoke-prod-project

# Stitch a request timeline
python3 -m lumber_mill.cli stitch --project spoke-prod-project --window-minutes 1440

# Generate Log Analytics SQL
python3 -m lumber_mill.cli sql --project spoke-prod-project --trace-id <TRACE_ID>

# Start local Web UI (http://127.0.0.1:8766)
python3 -m lumber_mill.cli serve
```

## Cloud Run Deployment (Behind IAP)

```bash
gcloud run deploy lumber-mill \
  --source . \
  --region asia-southeast1 \
  --min-instances 0 \
  --no-allow-unauthenticated
```

Grant the Cloud Run service account read-only roles (`roles/logging.viewer`, `roles/cloudtrace.user`, `roles/iam.securityReviewer`, `roles/modelarmor.viewer`, `roles/networkservices.viewer`, `roles/aiplatform.viewer`, and `roles/serviceusage.serviceUsageViewer`) on target spoke projects.

## Tests

```bash
python3 -m unittest discover -s tests -v
```
