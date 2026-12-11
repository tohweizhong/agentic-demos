# Antigravity CLI, CI/CD, and Cloud Run Canary Prototype

Sanitized end-to-end reference implementation combining feature-branch rules, headless Antigravity CLI (`agy -p`) PR review with silent-denial protection, Cloud Build tests and vulnerability scans, Cloud Deploy manual approvals, Cloud Run 20% canary and revert (`min-instances=0`), Cloud Monitoring 5xx alerts, and automated cleanup.

## Architecture

```text
Feature Branch (feat/*)
   |
   +--> GitHub Actions: check_feature_branch.sh + pytest + ruff + agy -p (plan mode)
   |
Merge to main / Cloud Build (asia-southeast1)
   |
   +--> Step 0: pytest + ruff + AST/secret static_scan.py
   +--> Step 1-2: Docker build (python:3.12-slim, non-root) + Artifact Registry push
   +--> Step 3: Artifact Analysis Container Scanning gate (CRITICAL=0)
   +--> Step 4: gcloud deploy releases create (Skaffold v4beta7)
           |
           +--> Target: staging (automatic deploy, minScale=0)
           +--> Target: prod (requireApproval: true -> 20% canary -> 100% stable or rollback)
                   |
                   +--> Cloud Monitoring: 5xx request_count alert policy
```

## Directory Layout

| Path | Purpose |
|---|---|
| `app/` | Python 3.12 standard-library HTTP service (`PORT=8080`, `/`, `/healthz`, `/version`, `/error`) and non-root `Dockerfile`. |
| `tests/` | Unit tests for the HTTP service and CI guardrails (`agy_pr_review.py`, `static_scan.py`, `check_feature_branch.sh`). |
| `scripts/agy_pr_review.py` | Headless `agy --mode plan --output-format json -p=...` wrapper that fails when `denied_actions` is non-empty or `response` is blank. |
| `scripts/check_feature_branch.sh` | Rejects `main`/`master` and enforces `^(feat\|fix\|chore\|ci)/...` branch names. |
| `scripts/static_scan.py` | Checks Python/config files for secret patterns, `eval`/`exec`, and `shell=True`. |
| `scripts/cleanup.sh` | Idempotent teardown for Cloud Monitoring policies, Cloud Deploy pipeline/targets, Cloud Run services, and Artifact Registry repo. |
| `.gemini/antigravity-cli/settings.json` | Read-only Antigravity CLI tool permissions (`git diff`, `read_file`) blocking writes and pushes. |
| `workflows/feature-branch-ci.yml` | GitHub Actions PR workflow running branch rules, tests, static scans, and `agy -p` review via WIF. |
| `cloudbuild.yaml` | Cloud Build pipeline for tests, scans, image build/push, Artifact Registry vulnerability scan, and Cloud Deploy release. |
| `clouddeploy/` | Delivery pipeline (`20%` Cloud Run canary), `staging` and `prod` (`requireApproval: true`) targets, Skaffold manifest, and Cloud Run services (`minScale: "0"`). |
| `monitoring/alert-policy.json` | Cloud Monitoring alert policy triggering on `run.googleapis.com/request_count` with `response_code_class="5xx"`. |
| `CODELAB.md` | Seven-step CLaaT interactive codelab walking through the full setup, canary, revert, alerting, and cleanup. |

## Quick Start

See [CODELAB.md](CODELAB.md) for the full seven-step walkthrough, including IAM prerequisites (note that newer GCP projects execute Cloud Build using `<PROJECT_NUMBER>-compute@developer.gserviceaccount.com`), canary verification, rollback, and `scripts/cleanup.sh`.
