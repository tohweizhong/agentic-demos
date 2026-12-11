"""Unit tests for the Lumber Mill GEAP multi-project telemetry auditor."""

from __future__ import annotations

import unittest

from lumber_mill.auditor import (
    audit_projects,
    evaluate_adk_payload_capture,
    evaluate_audit_configs,
    evaluate_gateway_tracing,
    evaluate_model_armor_logging,
)


class FakeAuditClient:
    """Stub client simulating one compliant and one misconfigured spoke project."""

    def post_json(self, url: str, *, json_body=None, params=None):
        if "spoke-good:getIamPolicy" in url:
            return {
                "auditConfigs": [
                    {
                        "service": "allServices",
                        "auditLogConfigs": [{"logType": "DATA_READ"}, {"logType": "DATA_WRITE"}],
                    }
                ],
                "bindings": [{"role": "roles/cloudtrace.agent", "members": ["serviceAccount:agent@spoke-good.iam.gserviceaccount.com"]}],
            }
        if "spoke-bad:getIamPolicy" in url:
            return {
                "auditConfigs": [
                    {"service": "iap.googleapis.com", "auditLogConfigs": [{"logType": "DATA_READ"}]}
                ],
                "bindings": [],
            }
        return {}

    def get_json(self, url: str, *, params=None, allow_404: bool = False):
        if "spoke-good" in url:
            if url.endswith("/floorSetting"):
                return {
                    "aiPlatformFloorSetting": {"enableCloudLogging": True},
                    "googleMcpServerFloorSetting": {"enableCloudLogging": True},
                }
            if "/templates" in url and "asia-southeast1" in url:
                return {
                    "templates": [
                        {
                            "name": "projects/spoke-good/locations/asia-southeast1/templates/req",
                            "templateMetadata": {"enforcementType": "INSPECT_AND_BLOCK", "logSanitizeOperations": True},
                        }
                    ]
                }
            if "/services" in url:
                return {"services": [{"config": {"name": "cloudtrace.googleapis.com"}}, {"config": {"name": "telemetry.googleapis.com"}}]}
            if "/agentGateways" in url and "asia-southeast1" in url:
                return {"agentGateways": [{"name": "projects/spoke-good/locations/asia-southeast1/agentGateways/gw1"}]}
            if "/telemetryPolicies" in url and "asia-southeast1" in url:
                return {
                    "telemetryPolicies": [
                        {
                            "name": "projects/spoke-good/locations/asia-southeast1/telemetryPolicies/tp1",
                            "telemetryTarget": {
                                "resources": ["//networkservices.googleapis.com/projects/spoke-good/locations/asia-southeast1/agentGateways/gw1"]
                            },
                            "tracingConfiguration": {"samplingRate": 0.1, "parentBasedSampling": {"enabled": True}},
                        }
                    ]
                }
            if "/reasoningEngines" in url and "asia-southeast1" in url:
                return {
                    "reasoningEngines": [
                        {
                            "name": "projects/spoke-good/locations/asia-southeast1/reasoningEngines/111",
                            "displayName": "good-agent",
                            "spec": {
                                "identityType": "AGENT_IDENTITY",
                                "deploymentSpec": {
                                    "env": [
                                        {"name": "GOOGLE_CLOUD_AGENT_ENGINE_ENABLE_TELEMETRY", "value": "true"},
                                        {"name": "OTEL_SEMCONV_STABILITY_OPT_IN", "value": "gen_ai_latest_experimental"},
                                        {"name": "OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT", "value": "EVENT_ONLY"},
                                    ]
                                },
                            },
                        }
                    ]
                }
            if "/buckets" in url:
                return {"buckets": [{"name": "projects/spoke-good/locations/global/buckets/_Default", "analyticsEnabled": True}]}
            if "/links" in url:
                return {"links": [{"bigqueryDataset": {"datasetId": "projects/spoke-good/datasets/logs_ds"}}]}

        if "spoke-bad" in url:
            if url.endswith("/floorSetting"):
                return {"filterConfig": {"raiSettings": {}}}
            if "/templates" in url and "asia-southeast1" in url:
                return {
                    "templates": [
                        {
                            "name": "projects/spoke-bad/locations/asia-southeast1/templates/inspect-tpl",
                            "templateMetadata": {"enforcementType": "INSPECT_ONLY", "logSanitizeOperations": False},
                        }
                    ]
                }
            if "/services" in url:
                return {"services": []}
            if "/agentGateways" in url and "asia-southeast1" in url:
                return {"agentGateways": [{"name": "projects/spoke-bad/locations/asia-southeast1/agentGateways/gw-bad"}]}
            if "/reasoningEngines" in url and "asia-southeast1" in url:
                return {
                    "reasoningEngines": [
                        {
                            "name": "projects/spoke-bad/locations/asia-southeast1/reasoningEngines/222",
                            "displayName": "broken-otel-agent",
                            "spec": {
                                "deploymentSpec": {
                                    "env": [
                                        {"name": "GOOGLE_CLOUD_AGENT_ENGINE_ENABLE_TELEMETRY", "value": "true"},
                                        {"name": "OTEL_SEMCONV_STABILITY_OPT_IN", "value": "gen_ai_latest_experimental"},
                                        {"name": "OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT", "value": "true"},
                                    ]
                                }
                            },
                        }
                    ]
                }
        return {}


class AuditorTests(unittest.TestCase):
    def test_audit_configs_pass_and_fail(self) -> None:
        ok = evaluate_audit_configs(
            "spoke-a",
            [{"service": "allServices", "auditLogConfigs": [{"logType": "DATA_READ"}, {"logType": "DATA_WRITE"}]}],
        )
        self.assertEqual(ok.status, "PASS")

        bad = evaluate_audit_configs(
            "spoke-b",
            [{"service": "iap.googleapis.com", "auditLogConfigs": [{"logType": "DATA_READ"}, {"logType": "DATA_WRITE"}]}],
        )
        self.assertEqual(bad.status, "FAIL")
        self.assertIn("aiplatform.googleapis.com", bad.observed)
        self.assertIn("google_project_iam_audit_config", bad.terraform_fix)

    def test_model_armor_inspect_only_blind_spot(self) -> None:
        checks = evaluate_model_armor_logging(
            "spoke-b",
            {"filterConfig": {"raiSettings": {}}},
            [
                {
                    "name": "projects/spoke-b/locations/asia-southeast1/templates/t1",
                    "templateMetadata": {"enforcementType": "INSPECT_ONLY", "logSanitizeOperations": False},
                }
            ],
        )
        self.assertEqual(checks[0].status, "FAIL")
        self.assertEqual(checks[1].status, "FAIL")
        self.assertIn("logSanitizeOperations", checks[1].gcloud_fix)

    def test_adk_invalid_otel_combo_caught(self) -> None:
        checks = evaluate_adk_payload_capture(
            "spoke-b",
            [
                {
                    "name": "projects/spoke-b/locations/us-central1/reasoningEngines/9",
                    "displayName": "bad-agent",
                    "spec": {
                        "deploymentSpec": {
                            "env": [
                                {"name": "GOOGLE_CLOUD_AGENT_ENGINE_ENABLE_TELEMETRY", "value": "true"},
                                {"name": "OTEL_SEMCONV_STABILITY_OPT_IN", "value": "gen_ai_latest_experimental"},
                                {"name": "OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT", "value": "true"},
                            ]
                        }
                    },
                }
            ],
        )
        self.assertEqual(checks[0].status, "FAIL")
        self.assertIn("EVENT_ONLY", checks[0].recommendation)

    def test_gateway_telemetry_policy_missing_vs_valid(self) -> None:
        gws = [{"name": "projects/spoke-a/locations/us-central1/agentGateways/gw1"}]
        bad = evaluate_gateway_tracing("spoke-a", gws, [], [], set())
        self.assertTrue(any(c.status == "FAIL" for c in bad))

        good = evaluate_gateway_tracing(
            "spoke-a",
            gws,
            [
                {
                    "name": "projects/spoke-a/locations/us-central1/telemetryPolicies/tp1",
                    "telemetryTarget": {"resources": ["//networkservices.googleapis.com/projects/spoke-a/locations/us-central1/agentGateways/gw1"]},
                    "tracingConfiguration": {"parentBasedSampling": {"enabled": True}},
                }
            ],
            [{"role": "roles/cloudtrace.agent", "members": ["serviceAccount:a@b.iam.gserviceaccount.com"]}],
            {"cloudtrace.googleapis.com", "telemetry.googleapis.com"},
        )
        self.assertTrue(all(c.status == "PASS" for c in good))

    def test_multi_project_audit_end_to_end(self) -> None:
        report = audit_projects(FakeAuditClient(), ["spoke-good", "spoke-bad"], regions=["asia-southeast1"])  # type: ignore[arg-type]
        self.assertEqual(len(report.projects), 2)
        p_good, p_bad = report.projects
        self.assertEqual(p_good.fail_count, 0)
        self.assertGreaterEqual(p_good.pass_count, 5)
        self.assertGreaterEqual(p_bad.fail_count, 4)


if __name__ == "__main__":
    unittest.main()
