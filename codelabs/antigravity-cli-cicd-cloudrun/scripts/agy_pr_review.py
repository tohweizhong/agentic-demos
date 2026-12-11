#!/usr/bin/env python3
"""Run headless Antigravity CLI (agy -p) on a PR diff and reject silent denials."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from typing import Any


def validate_agy_envelope(payload: dict[str, Any]) -> tuple[bool, list[str]]:
    """Fail when agy returns denied_actions or an empty response body."""
    errors: list[str] = []
    status = str(payload.get("status", "")).upper()
    if status != "SUCCESS":
        errors.append(f"unexpected agy status: {status or 'missing'}")
    denied = payload.get("denied_actions") or []
    if denied:
        errors.append(f"silent tool denial detected: {denied}")
    response = (payload.get("response") or "").strip()
    if not response:
        errors.append("empty response from agy -p")
    return len(errors) == 0, errors


def build_agy_command(diff_text: str, model: str) -> list[str]:
    """Build the read-only headless agy command for CI PR review."""
    prompt = (
        "Review the git diff below. Do not run shell commands and do not edit files. "
        "List every logic bug, missing test, hardcoded secret, or IAM risk.\n\n"
        f"```diff\n{diff_text}\n```"
    )
    return [
        "agy",
        "--mode",
        "plan",
        "--model",
        model,
        "--output-format",
        "json",
        "--print-timeout",
        "4m",
        f"-p={prompt}",
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run headless agy PR review with denial guard.")
    parser.add_argument("--base-ref", default="origin/main", help="Git base ref for diff.")
    parser.add_argument("--model", default="gemini-4-hydrogen", help="Vertex AI model ID.")
    args = parser.parse_args(argv)

    diff_proc = subprocess.run(
        ["git", "diff", f"{args.base_ref}...HEAD"],
        text=True,
        capture_output=True,
        check=False,
    )
    if diff_proc.returncode != 0:
        print(diff_proc.stderr.strip() or "git diff failed", file=sys.stderr)
        return 1
    if not diff_proc.stdout.strip():
        print("No diff detected against base ref.")
        return 0

    env = dict(os.environ)
    env.setdefault("AGY_ADC_AUTH", "1")
    env.setdefault("AGY_CLI_DISABLE_AUTO_UPDATE", "true")
    proc = subprocess.run(
        build_agy_command(diff_proc.stdout, args.model),
        stdin=subprocess.DEVNULL,
        text=True,
        capture_output=True,
        env=env,
        check=False,
    )
    if proc.returncode != 0:
        print(proc.stderr.strip() or f"agy exited with {proc.returncode}", file=sys.stderr)
        return proc.returncode

    payload = json.loads(proc.stdout)
    ok, errors = validate_agy_envelope(payload)
    if not ok:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        return 2
    print(payload["response"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
