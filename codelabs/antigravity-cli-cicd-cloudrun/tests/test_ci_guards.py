"""Tests for Antigravity CLI silent-denial guard, static scan, and branch rules."""

from __future__ import annotations

import pathlib
import subprocess

from scripts.agy_pr_review import validate_agy_envelope
from scripts.static_scan import scan_directory

ROOT = pathlib.Path(__file__).resolve().parent.parent


def test_agy_envelope_rejects_silent_denied_actions() -> None:
    # Even when agy exits 0 with status SUCCESS, denied_actions must fail CI.
    ok, errors = validate_agy_envelope({
        "status": "SUCCESS",
        "denied_actions": ["command(git diff HEAD)"],
        "response": "",
    })
    assert not ok
    assert any("silent tool denial" in item for item in errors)
    assert any("empty response" in item for item in errors)


def test_agy_envelope_accepts_valid_review() -> None:
    ok, errors = validate_agy_envelope({
        "status": "SUCCESS",
        "denied_actions": [],
        "response": "No issues found in diff.",
    })
    assert ok and errors == []


def test_static_scan_passes_on_repo() -> None:
    assert scan_directory(ROOT) == []


def test_static_scan_catches_eval_and_shell_true(tmp_path: pathlib.Path) -> None:
    bad = tmp_path / "bad.py"
    bad.write_text("import subprocess\neval('1+1')\nsubprocess.run('ls', shell=True)\n", encoding="utf-8")
    findings = scan_directory(tmp_path)
    assert len(findings) == 2


def test_feature_branch_script_blocks_main_and_allows_feat() -> None:
    script = ROOT / "scripts" / "check_feature_branch.sh"
    blocked = subprocess.run(["bash", str(script), "main"], capture_output=True, text=True, check=False)
    assert blocked.returncode == 1
    allowed = subprocess.run(["bash", str(script), "feat/add-canary-probe"], capture_output=True, text=True, check=False)
    assert allowed.returncode == 0
