#!/usr/bin/env python3
"""Static security and secret hygiene scan for Cloud Build."""

from __future__ import annotations

import ast
import pathlib
import re
import sys

SECRET_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("Private key block", re.compile(r"BEGIN [A-Z0-9 ]*PRIVATE KEY")),
    ("Google API key", re.compile(r"AIza[0-9A-Za-z_-]{30,}")),
    ("OAuth token", re.compile(r"ya29\.[0-9A-Za-z._-]{20,}")),
    ("GitHub token", re.compile(r"(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}")),
]

FORBIDDEN_CALLS = {"eval", "exec"}


def scan_directory(root: pathlib.Path) -> list[str]:
    """Scan Python and config files for secrets and unsafe dynamic execution."""
    findings: list[str] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file() or ".git" in path.parts or "__pycache__" in path.parts:
            continue
        if path.suffix not in {".py", ".yaml", ".yml", ".json", ".sh", ".md"}:
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        rel = path.relative_to(root)
        for lineno, line in enumerate(text.splitlines(), start=1):
            for label, pattern in SECRET_PATTERNS:
                if pattern.search(line):
                    findings.append(f"{rel}:{lineno}: {label}")
        if path.suffix == ".py" and path.name != "static_scan.py":
            tree = ast.parse(text, filename=str(rel))
            for node in ast.walk(tree):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                    if node.func.id in FORBIDDEN_CALLS:
                        findings.append(f"{rel}:{node.lineno}: forbidden call '{node.func.id}'")
                if isinstance(node, ast.Call):
                    for kw in node.keywords:
                        if kw.arg == "shell" and isinstance(kw.value, ast.Constant) and kw.value.value is True:
                            findings.append(f"{rel}:{node.lineno}: forbidden shell=True")
    return findings


def main() -> int:
    root = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path(".")
    findings = scan_directory(root.resolve())
    if findings:
        for item in findings:
            print(f"SCAN FAIL: {item}", file=sys.stderr)
        return 1
    print("Static and secret scan passed with 0 findings.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
