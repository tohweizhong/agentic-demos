#!/usr/bin/env python3
"""Headless Gemini Enterprise CLI verifier (supports sg, global, us, eu)."""

from __future__ import annotations

import argparse
import json
import os
import sys

from ge_client import GeConfig, list_agents, stream_assist


def main() -> int:
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument("--project", default=os.environ.get("GCP_PROJECT_ID", ""))
  parser.add_argument("--location", default=os.environ.get("GE_LOCATION", "sg"))
  parser.add_argument("--engine", default=os.environ.get("GE_ENGINE_ID", ""))
  parser.add_argument("--list-agents", action="store_true")
  parser.add_argument("--query", default="")
  parser.add_argument("--follow-up", default="")
  parser.add_argument("--agent-id", default="")
  args = parser.parse_args()

  cfg = GeConfig(project_id=args.project, location=args.location, engine_id=args.engine)

  if args.list_agents:
    agents = list_agents(cfg)
    print(json.dumps({"agents": agents}, indent=2))
    if not args.query:
      return 0

  if not args.query:
    print("Pass --list-agents or --query.", file=sys.stderr)
    return 1

  turn1 = stream_assist(cfg, args.query, agent_id=args.agent_id or None)
  print("=== TURN 1 ===")
  print(json.dumps({
      "state": turn1["state"],
      "session": turn1["session"],
      "assist_token": turn1["assist_token"],
      "text": turn1["text"],
  }, indent=2))

  if args.follow_up and turn1["session"]:
    turn2 = stream_assist(
        cfg,
        args.follow_up,
        session=turn1["session"],
        agent_id=args.agent_id or None,
    )
    print("=== TURN 2 ===")
    print(json.dumps({
        "state": turn2["state"],
        "session": turn2["session"],
        "assist_token": turn2["assist_token"],
        "text": turn2["text"],
    }, indent=2))
  return 0


if __name__ == "__main__":
  raise SystemExit(main())
