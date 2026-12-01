#!/usr/bin/env python3
"""Headless Gemini Enterprise (Discovery Engine) REST client.

Supports global, us, eu, and sg endpoints for:
- Discovering registered agents (v1alpha agents.list)
- Multi-turn streaming queries via streamAssist (v1)
- Optional targeted agent routing via agentsSpec.agentSpecs[].agentId
- Optional session file attachments via v1alpha sessions:addContextFile
"""

from __future__ import annotations

import base64
import json
import subprocess
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class GeConfig:
  project_id: str
  location: str
  engine_id: str
  collection: str = "default_collection"
  assistant_id: str = "default_assistant"


def api_host(location: str) -> str:
  loc = location.strip().lower()
  if loc == "global":
    return "discoveryengine.googleapis.com"
  return f"{loc}-discoveryengine.googleapis.com"


def get_gcloud_token() -> str:
  proc = subprocess.run(
      ["gcloud", "auth", "print-access-token"],
      capture_output=True,
      text=True,
      check=False,
  )
  if proc.returncode != 0 or not proc.stdout.strip():
    raise RuntimeError(f"Failed to read gcloud access token: {proc.stderr.strip()}")
  return proc.stdout.strip()


def build_agents_list_url(cfg: GeConfig) -> str:
  host = api_host(cfg.location)
  return (
      f"https://{host}/v1alpha/projects/{cfg.project_id}/locations/{cfg.location}"
      f"/collections/{cfg.collection}/engines/{cfg.engine_id}"
      f"/assistants/{cfg.assistant_id}/agents"
  )


def build_stream_assist_url(cfg: GeConfig, api_version: str = "v1") -> str:
  host = api_host(cfg.location)
  return (
      f"https://{host}/{api_version}/projects/{cfg.project_id}/locations/{cfg.location}"
      f"/collections/{cfg.collection}/engines/{cfg.engine_id}"
      f"/assistants/{cfg.assistant_id}:streamAssist"
  )


def build_add_context_file_url(cfg: GeConfig, session_name: str) -> str:
  host = api_host(cfg.location)
  return f"https://{host}/v1alpha/{session_name}:addContextFile"


def build_stream_assist_payload(
    query_text: str,
    session: str | None = None,
    agent_id: str | None = None,
    file_ids: list[str] | None = None,
) -> dict[str, Any]:
  body: dict[str, Any] = {"query": {"text": query_text}}
  if session:
    body["session"] = session
  if agent_id:
    body["agentsSpec"] = {"agentSpecs": [{"agentId": agent_id}]}
  if file_ids:
    body["fileIds"] = list(file_ids)
  return body


def parse_stream_assist_chunks(chunks: list[dict[str, Any]]) -> dict[str, Any]:
  answer_parts: list[str] = []
  thought_parts: list[str] = []
  session_name = ""
  assist_token = ""
  answer_state = ""

  for chunk in chunks:
    if not isinstance(chunk, dict):
      continue
    if chunk.get("assistToken"):
      assist_token = str(chunk["assistToken"])
    s_info = chunk.get("sessionInfo") or {}
    if s_info.get("session"):
      session_name = str(s_info["session"])
    ans = chunk.get("answer") or {}
    if ans.get("state"):
      answer_state = str(ans["state"])
    for reply in ans.get("replies") or []:
      content = (reply.get("groundedContent") or {}).get("content") or {}
      text = content.get("text")
      if not text:
        continue
      if content.get("thought"):
        thought_parts.append(str(text))
      else:
        answer_parts.append(str(text))

  return {
      "text": "".join(answer_parts).strip(),
      "thoughts": "".join(thought_parts).strip(),
      "session": session_name,
      "assist_token": assist_token,
      "state": answer_state,
      "chunk_count": len(chunks),
  }


def _http_json(
    url: str,
    token: str,
    quota_project: str,
    method: str = "GET",
    payload: dict[str, Any] | None = None,
    timeout: int = 90,
) -> Any:
  headers = {
      "Authorization": f"Bearer {token}",
      "X-Goog-User-Project": quota_project,
  }
  data = None
  if payload is not None:
    headers["Content-Type"] = "application/json"
    data = json.dumps(payload).encode("utf-8")
  req = urllib.request.Request(url, data=data, headers=headers, method=method)
  try:
    with urllib.request.urlopen(req, timeout=timeout) as resp:
      raw = resp.read().decode("utf-8")
      return json.loads(raw) if raw.strip() else {}
  except urllib.error.HTTPError as exc:
    detail = exc.read().decode("utf-8", errors="replace")
    raise RuntimeError(f"HTTP {exc.code} from {url}: {detail}") from exc


def list_agents(cfg: GeConfig, token: str | None = None) -> list[dict[str, Any]]:
  tok = token or get_gcloud_token()
  data = _http_json(build_agents_list_url(cfg), tok, cfg.project_id, method="GET")
  agents = []
  for item in data.get("agents") or []:
    name = str(item.get("name", ""))
    agent_id = name.rsplit("/", 1)[-1] if "/" in name else name
    kind = "built-in"
    if "adkAgentDefinition" in item:
      kind = "adk"
    elif "lowCodeAgentDefinition" in item or "workflowAgentDefinition" in item:
      kind = "workflow/low-code"
    agents.append({
        "agent_id": agent_id,
        "display_name": item.get("displayName", agent_id),
        "description": item.get("description", ""),
        "kind": kind,
        "state": item.get("state", ""),
        "invocation_mode": (item.get("agentInvocationSpec") or {}).get("invocationMode", "DEFAULT"),
    })
  return agents


def stream_assist(
    cfg: GeConfig,
    query_text: str,
    session: str | None = None,
    agent_id: str | None = None,
    file_ids: list[str] | None = None,
    token: str | None = None,
) -> dict[str, Any]:
  tok = token or get_gcloud_token()
  payload = build_stream_assist_payload(
      query_text=query_text,
      session=session,
      agent_id=agent_id,
      file_ids=file_ids,
  )
  raw_chunks = _http_json(
      build_stream_assist_url(cfg),
      tok,
      cfg.project_id,
      method="POST",
      payload=payload,
  )
  chunks = raw_chunks if isinstance(raw_chunks, list) else [raw_chunks]
  parsed = parse_stream_assist_chunks(chunks)
  parsed["request_url"] = build_stream_assist_url(cfg)
  parsed["request_body"] = payload
  return parsed


def add_context_file(
    cfg: GeConfig,
    session_name: str,
    file_name: str,
    mime_type: str,
    raw_bytes: bytes,
    token: str | None = None,
) -> dict[str, Any]:
  tok = token or get_gcloud_token()
  payload = {
      "fileName": file_name,
      "mimeType": mime_type,
      "fileContents": base64.b64encode(raw_bytes).decode("ascii"),
  }
  return _http_json(
      build_add_context_file_url(cfg, session_name),
      tok,
      cfg.project_id,
      method="POST",
      payload=payload,
  )
