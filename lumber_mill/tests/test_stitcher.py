"""Unit tests for Lumber Mill trace stitcher, SQL builder, and FastAPI/MCP endpoints."""

from __future__ import annotations

import unittest

from fastapi.testclient import TestClient

from lumber_mill import server
from lumber_mill.sql_builder import build_log_analytics_sql
from lumber_mill.stitcher import (
    build_logging_filter,
    classify_identity,
    normalize_log_entry,
    normalize_trace_spans,
    stitch_entries_and_traces,
)


class FakeStitchClient:
    """Deterministic stub client returning sample Cloud Logging and Trace payloads."""

    def post_json(self, url: str, *, json_body=None, params=None):
        if "entries:list" in url:
            return {
                "entries": [
                    {
                        "timestamp": "2026-12-07T10:00:01Z",
                        "logName": "projects/spoke-prod-project/logs/aiplatform.googleapis.com%2Freasoning_engine_stdout",
                        "trace": "projects/spoke-prod-project/traces/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
                        "resource": {
                            "type": "aiplatform.googleapis.com/ReasoningEngine",
                            "labels": {"reasoning_engine_id": "123456"},
                        },
                        "textPayload": "Starting ADK agent turn",
                    },
                    {
                        "timestamp": "2026-12-07T10:00:02Z",
                        "logName": "projects/spoke-prod-project/logs/networkservices.googleapis.com%2Fgateway_requests",
                        "resource": {
                            "type": "networkservices.googleapis.com/Gateway",
                            "labels": {"gateway_name": "egress-gw"},
                        },
                        "httpRequest": {
                            "requestMethod": "POST",
                            "requestUrl": "https://mcp.example.internal/tools/call",
                            "status": 200,
                            "latency": "0.085s",
                        },
                        "jsonPayload": {
                            "authzPolicyInfo": {
                                "result": "ALLOWED",
                                "policies": [{"name": "iap-policy", "result": "ALLOWED"}],
                            },
                            "agentGatewayInfo": {
                                "mcpInfo": {"method": "tools/call", "toolName": "lookup_ticket"}
                            },
                        },
                    },
                ]
            }
        return {}

    def get_json(self, url: str, *, params=None, allow_404: bool = False):
        if "/traces/" in url:
            return {
                "traceId": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
                "spans": [
                    {
                        "spanId": "1",
                        "name": "invoke_agent",
                        "startTime": "2026-12-07T10:00:00.500Z",
                        "endTime": "2026-12-07T10:00:02.500Z",
                    },
                    {
                        "spanId": "2",
                        "parentSpanId": "999",
                        "name": "execute_tool",
                        "startTime": "2026-12-07T10:00:01.500Z",
                        "endTime": "2026-12-07T10:00:01.900Z",
                    },
                ],
            }
        return {}


class StitcherTests(unittest.TestCase):
    def test_identity_classification(self) -> None:
        ident, kind = classify_identity("spiffe://trust.domain/ns/agents/sa/worker")
        self.assertEqual(kind, "autonomous_spiffe_id")
        self.assertIn("spiffe://", ident)

        ident2, kind2 = classify_identity(
            "principal://agents.global.org-123.system.id.goog/resources/aiplatform/projects/1/locations/us/reasoningEngines/2"
        )
        self.assertEqual(kind2, "autonomous_agent_identity")

        ident3, kind3 = classify_identity("12345-compute@developer.gserviceaccount.com")
        self.assertEqual(kind3, "host_service_account_fallback")

        ident4, kind4 = classify_identity(
            "service-1@proj.iam.gserviceaccount.com",
            [{"firstPartyPrincipal": {"principalEmail": "alice@example.com"}}],
        )
        self.assertEqual(kind4, "delegated_token")
        self.assertIn("alice@example.com", ident4)

    def test_normalize_model_armor_and_iap_and_semantic_gov(self) -> None:
        ma_entry = {
            "timestamp": "2026-12-07T10:00:03Z",
            "logName": "projects/spoke-prod-project/logs/modelarmor.googleapis.com%2Fsanitize_operations",
            "resource": {"type": "modelarmor.googleapis.com/SanitizeOperation", "labels": {"template_id": "req-tpl", "location": "asia-southeast1"}},
            "labels": {"modelarmor.googleapis.com/client_correlation_id": "corr-42"},
            "jsonPayload": {
                "operationType": "SANITIZE_USER_PROMPT",
                "sanitizationResult": {
                    "sanitizationVerdict": "MODEL_ARMOR_SANITIZATION_VERDICT_BLOCK",
                    "filterMatchState": "MATCH_FOUND",
                    "filterResults": {
                        "pi_and_jailbreak": {
                            "piAndJailbreakFilterResult": {
                                "matchState": "MATCH_FOUND",
                                "confidenceLevel": "HIGH",
                            }
                        }
                    },
                },
            },
        }
        ev_ma = normalize_log_entry(ma_entry)
        self.assertEqual(ev_ma.stream, "model_armor")
        self.assertEqual(ev_ma.enforcement_mode, "INSPECT_AND_BLOCK")
        self.assertIn("pi_and_jailbreak(HIGH)", ev_ma.summary)
        self.assertTrue(ev_ma.broken_trace_link)

        sg_entry = {
            "timestamp": "2026-12-07T10:00:02Z",
            "logName": "projects/spoke-prod-project/logs/semantic-governance-policy",
            "jsonPayload": {"verdict": "DENY", "evaluations": [{"toolName": "drop_db", "verdict": "DENY"}]},
        }
        ev_sg = normalize_log_entry(sg_entry)
        self.assertEqual(ev_sg.stream, "agent_gateway")
        self.assertEqual(ev_sg.verdict, "DENY")

        iap_entry = {
            "timestamp": "2026-12-07T10:00:01Z",
            "logName": "projects/spoke-prod-project/logs/cloudaudit.googleapis.com%2Fdata_access",
            "protoPayload": {
                "serviceName": "iap.googleapis.com",
                "methodName": "GatekeeperAuthorizer.AuthorizeUser",
                "status": {"code": 7, "message": "Permission Denied."},
                "authenticationInfo": {"principalEmail": "spiffe://agent/1"},
            },
        }
        ev_iap = normalize_log_entry(iap_entry)
        self.assertEqual(ev_iap.verdict, "DENY")
        self.assertEqual(ev_iap.identity_kind, "autonomous_spiffe_id")

    def test_broken_trace_spans_detected(self) -> None:
        spans = normalize_trace_spans(
            {
                "traceId": "abc123",
                "spans": [
                    {"spanId": "1", "name": "invoke_agent", "startTime": "2026-12-07T10:00:00Z", "endTime": "2026-12-07T10:00:01Z"},
                    {"spanId": "2", "parentSpanId": "missing", "name": "execute_tool", "startTime": "2026-12-07T10:00:00.2Z", "endTime": "2026-12-07T10:00:00.5Z"},
                ],
            }
        )
        self.assertEqual(len(spans), 2)
        self.assertTrue(all(s.broken_trace_link for s in spans))

    def test_filter_and_sql_builder(self) -> None:
        flt = build_logging_filter(
            project_id="spoke-prod-project",
            trace_id="projects/spoke-prod-project/traces/deadbeef",
            correlation_id="corr-1",
            window_minutes=30,
        )
        self.assertIn('trace="projects/spoke-prod-project/traces/deadbeef"', flt)
        self.assertIn('client_correlation_id', flt)

        sql = build_log_analytics_sql(
            project_id="spoke-prod-project",
            trace_id="deadbeef",
        )
        self.assertIn("projects/spoke-prod-project/traces/deadbeef", sql)
        self.assertIn("sanitize_operations", sql)

    def test_server_and_mcp_endpoints(self) -> None:
        orig_factory = server.get_client
        server.get_client = lambda: FakeStitchClient()  # type: ignore[assignment]
        try:
            tc = TestClient(server.app)
            h = tc.get("/api/health")
            self.assertEqual(h.status_code, 200)
            self.assertEqual(h.json()["status"], "ok")

            res = tc.post(
                "/api/stitch",
                json={"project_id": "spoke-prod-project", "trace_id": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"},
            )
            self.assertEqual(res.status_code, 200)
            body = res.json()
            self.assertEqual(body["summary"]["total_events"], 4)
            self.assertGreaterEqual(body["summary"]["broken_trace_links"], 2)

            mcp = tc.post(
                "/mcp",
                json={
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "tools/call",
                    "params": {
                        "name": "stitch_geap_trace",
                        "arguments": {"project_id": "spoke-prod-project", "trace_id": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"},
                    },
                },
            )
            self.assertEqual(mcp.status_code, 200)
            self.assertIn("content", mcp.json()["result"])
        finally:
            server.get_client = orig_factory


if __name__ == "__main__":
    unittest.main()
