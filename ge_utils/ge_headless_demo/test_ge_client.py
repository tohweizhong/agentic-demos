#!/usr/bin/env python3
"""Unit tests for ge_client.py."""

from __future__ import annotations

import unittest

from ge_client import (
    GeConfig,
    api_host,
    build_add_context_file_url,
    build_agents_list_url,
    build_stream_assist_payload,
    build_stream_assist_url,
    parse_stream_assist_chunks,
)


class GeClientTest(unittest.TestCase):

  def test_api_host_routes_global_and_regional(self) -> None:
    self.assertEqual(api_host("global"), "discoveryengine.googleapis.com")
    self.assertEqual(api_host("sg"), "sg-discoveryengine.googleapis.com")
    self.assertEqual(api_host("eu"), "eu-discoveryengine.googleapis.com")

  def test_urls_match_expected_versions(self) -> None:
    cfg = GeConfig("p1", "sg", "eng1")
    self.assertIn("https://sg-discoveryengine.googleapis.com/v1alpha/", build_agents_list_url(cfg))
    self.assertIn("https://sg-discoveryengine.googleapis.com/v1/", build_stream_assist_url(cfg))
    self.assertIn(
        "/v1alpha/projects/p1/locations/sg/collections/default_collection/engines/eng1/sessions/s1:addContextFile",
        build_add_context_file_url(
            cfg,
            "projects/p1/locations/sg/collections/default_collection/engines/eng1/sessions/s1",
        ),
    )

  def test_stream_assist_payload_and_chunk_parsing(self) -> None:
    payload = build_stream_assist_payload("hello", session="s1", agent_id="123", file_ids=["f1"])
    self.assertEqual(payload["agentsSpec"], {"agentSpecs": [{"agentId": "123"}]})
    self.assertEqual(payload["fileIds"], ["f1"])

    chunks = [
        {
            "assistToken": "tok-1",
            "sessionInfo": {"session": "projects/p1/locations/sg/sessions/99"},
            "answer": {
                "state": "IN_PROGRESS",
                "replies": [
                    {"groundedContent": {"content": {"text": "Thinking...", "thought": True}}},
                    {"groundedContent": {"content": {"text": "SG_"}}},
                ],
            },
        },
        {
            "answer": {
                "state": "SUCCEEDED",
                "replies": [{"groundedContent": {"content": {"text": "OK"}}}],
            }
        },
    ]
    parsed = parse_stream_assist_chunks(chunks)
    self.assertEqual(parsed["text"], "SG_OK")
    self.assertEqual(parsed["thoughts"], "Thinking...")
    self.assertEqual(parsed["session"], "projects/p1/locations/sg/sessions/99")
    self.assertEqual(parsed["assist_token"], "tok-1")
    self.assertEqual(parsed["state"], "SUCCEEDED")


if __name__ == "__main__":
  unittest.main()
