#!/usr/bin/env python3
"""Minimal zero-dependency HTTP server for the Headless GE App Demo."""

from __future__ import annotations

import argparse
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from ge_client import GeConfig, list_agents, stream_assist

INDEX_HTML = (Path(__file__).resolve().parent / "index.html").read_text(encoding="utf-8")


def make_handler(default_cfg: GeConfig) -> type[BaseHTTPRequestHandler]:
  class Handler(BaseHTTPRequestHandler):
    def _send_json(self, code: int, body: dict[str, Any]) -> None:
      raw = json.dumps(body).encode("utf-8")
      self.send_response(code)
      self.send_header("Content-Type", "application/json")
      self.send_header("Content-Length", str(len(raw)))
      self.end_headers()
      self.wfile.write(raw)

    def _read_json(self) -> dict[str, Any]:
      length = int(self.headers.get("Content-Length", "0"))
      raw = self.rfile.read(length) if length > 0 else b"{}"
      return json.loads(raw.decode("utf-8"))

    def _cfg_from(self, data: dict[str, Any]) -> GeConfig:
      return GeConfig(
          project_id=str(data.get("project_id") or default_cfg.project_id),
          location=str(data.get("location") or default_cfg.location),
          engine_id=str(data.get("engine_id") or default_cfg.engine_id),
      )

    def do_GET(self) -> None:
      if self.path in {"/", "/index.html"}:
        raw = INDEX_HTML.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)
        return
      if self.path == "/api/config":
        self._send_json(200, {
            "project_id": default_cfg.project_id,
            "location": default_cfg.location,
            "engine_id": default_cfg.engine_id,
        })
        return
      self._send_json(404, {"error": "Not found"})

    def do_POST(self) -> None:
      try:
        data = self._read_json()
        cfg = self._cfg_from(data)
        if self.path == "/api/agents":
          self._send_json(200, {"agents": list_agents(cfg)})
          return
        if self.path == "/api/chat":
          res = stream_assist(
              cfg=cfg,
              query_text=str(data.get("query", "")),
              session=data.get("session") or None,
              agent_id=data.get("agent_id") or None,
              file_ids=data.get("file_ids") or None,
          )
          self._send_json(200, res)
          return
        self._send_json(404, {"error": "Not found"})
      except Exception as exc:  # pylint: disable=broad-except
        self._send_json(500, {"error": str(exc)})

  return Handler


def main() -> int:
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument("--host", default="127.0.0.1")
  parser.add_argument("--port", type=int, default=8090)
  parser.add_argument("--project", default=os.environ.get("GCP_PROJECT_ID", ""))
  parser.add_argument("--location", default=os.environ.get("GE_LOCATION", "sg"))
  parser.add_argument("--engine", default=os.environ.get("GE_ENGINE_ID", ""))
  args = parser.parse_args()

  cfg = GeConfig(project_id=args.project, location=args.location, engine_id=args.engine)
  server = ThreadingHTTPServer((args.host, args.port), make_handler(cfg))
  print(f"Headless GE Demo listening on http://{args.host}:{args.port} ({cfg.project_id}/{cfg.location}/{cfg.engine_id})")
  server.serve_forever()
  return 0


if __name__ == "__main__":
  raise SystemExit(main())
