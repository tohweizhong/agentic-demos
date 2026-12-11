"""BigQuery Log Analytics SQL builder and optional executor for GEAP logs."""

from __future__ import annotations

from typing import Any

from lumber_mill.gcp_client import GcpRestClient


def build_log_analytics_sql(
    *,
    project_id: str,
    dataset_table: str = "_Default._AllLogs",
    trace_id: str | None = None,
    correlation_id: str | None = None,
    lookback_hours: int = 24,
    limit: int = 200,
) -> str:
    """Build a Standard SQL query for Cloud Logging Log Analytics or linked BigQuery.

    Args:
        project_id: Google Cloud project ID owning the logs.
        dataset_table: Fully qualified or dataset-relative Log Analytics table
            (for example `_Default._AllLogs` or `project.dataset._AllLogs`).
        trace_id: Optional 32-char hex Cloud Trace ID to filter and join on.
        correlation_id: Optional Model Armor client correlation ID.
        lookback_hours: Time window lookback in hours when trace_id is omitted.
        limit: Maximum rows to return.
    """
    where_clauses = [
        f"timestamp >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL {int(lookback_hours)} HOUR)",
        """(
      log_name LIKE '%aiplatform.googleapis.com%2Freasoning_engine%'
      OR log_name LIKE '%aiplatform.googleapis.com%2Ftask_activity%'
      OR log_name LIKE '%aiplatform.googleapis.com%2Fagent_activity%'
      OR log_name LIKE '%networkservices.googleapis.com%2Fgateway_requests%'
      OR log_name LIKE '%networkservices.googleapis.com%2Fagent_gateway%'
      OR log_name LIKE '%semantic-governance-policy%'
      OR log_name LIKE '%modelarmor.googleapis.com%2Fsanitize_operations%'
      OR JSON_VALUE(proto_payload.serviceName) IN (
        'iap.googleapis.com',
        'modelarmor.googleapis.com',
        'sts.googleapis.com',
        'iamcredentials.googleapis.com',
        'aiplatform.googleapis.com'
      )
      OR JSON_VALUE(labels.`is_agentic`) = 'true'
    )""",
    ]

    if trace_id:
        clean_tid = trace_id.split("/")[-1].strip()
        trace_path = f"projects/{project_id}/traces/{clean_tid}"
        if correlation_id:
            where_clauses.append(
                f"(trace = '{trace_path}' OR JSON_VALUE(labels.`modelarmor.googleapis.com/client_correlation_id`) = '{correlation_id}')"
            )
        else:
            where_clauses.append(f"trace = '{trace_path}'")
    elif correlation_id:
        where_clauses.append(
            f"JSON_VALUE(labels.`modelarmor.googleapis.com/client_correlation_id`) = '{correlation_id}'"
        )

    where_sql = "\n  AND ".join(where_clauses)
    return f"""-- Lumber Mill GEAP Log Analytics SQL (BigQuery Standard SQL)
SELECT
  timestamp,
  CASE
    WHEN log_name LIKE '%reasoning_engine%'
      OR log_name LIKE '%task_activity%'
      OR log_name LIKE '%agent_activity%' THEN 'agent_engine'
    WHEN log_name LIKE '%gateway_requests%'
      OR log_name LIKE '%agent_gateway%'
      OR log_name LIKE '%semantic-governance-policy%'
      OR JSON_VALUE(proto_payload.serviceName) = 'iap.googleapis.com' THEN 'agent_gateway'
    WHEN log_name LIKE '%sanitize_operations%'
      OR JSON_VALUE(proto_payload.serviceName) = 'modelarmor.googleapis.com' THEN 'model_armor'
    ELSE 'agent_identity'
  END AS geap_stream,
  severity,
  trace,
  span_id,
  log_name,
  resource.type AS resource_type,
  JSON_VALUE(proto_payload.serviceName) AS audit_service,
  JSON_VALUE(proto_payload.methodName) AS audit_method,
  JSON_VALUE(proto_payload.authenticationInfo.principalEmail) AS principal_email,
  JSON_VALUE(json_payload.authzPolicyInfo.result) AS gateway_authz_result,
  JSON_VALUE(json_payload.agentGatewayInfo.mcpInfo.method) AS mcp_method,
  JSON_VALUE(json_payload.sanitizationResult.sanitizationVerdict) AS model_armor_verdict,
  JSON_VALUE(json_payload.verdict) AS semantic_governance_verdict,
  JSON_VALUE(labels.`is_agentic`) AS is_agentic_label,
  text_payload
FROM `{dataset_table}`
WHERE
  {where_sql}
ORDER BY timestamp ASC
LIMIT {int(limit)};
"""


def run_bigquery_sql(
    client: GcpRestClient,
    project_id: str,
    sql: str,
    *,
    location: str = "US",
) -> dict[str, Any]:
    """Execute a Standard SQL query via BigQuery REST jobs.query."""
    url = f"https://bigquery.googleapis.com/bigquery/v2/projects/{project_id}/queries"
    return client.post_json(
        url,
        json_body={
            "query": sql,
            "useLegacySql": False,
            "location": location,
            "timeoutMs": 15000,
        },
    )
