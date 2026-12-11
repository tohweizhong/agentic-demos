id: antigravity-cli-cicd-cloudrun
summary: Build and verify an Antigravity CLI, Cloud Build, Cloud Deploy, Cloud Run canary, and Cloud Monitoring pipeline.
categories: Cloud, DevOps, AI
environments: Web
status: Draft
feedback link: https://github.com/tohweizhong/agentic-demos/issues
authors: Weizhong Toh
tags: cloud-run, cloud-build, cloud-deploy, antigravity-cli, canary

# Antigravity CLI, CI/CD, and Cloud Run Canary Pipeline

## 1. Overview & Objectives
Duration: 0:03:00

In this codelab, you build and verify a guarded software delivery pipeline on Google Cloud in `asia-southeast1`. Every Cloud Run service uses `minScale: "0"` so idle compute costs stay near zero.

### What you will learn
* How to block direct commits to `main` and guard headless Antigravity CLI (`agy -p`) PR reviews against silent tool denials.
* How to run unit tests, AST security scans, and Artifact Registry On-Demand Vulnerability Scans inside Cloud Build.
* How to gate production releases with Cloud Deploy `requireApproval: true`, roll out a 20% Cloud Run canary, and revert safely.
* How to alert on Cloud Run `5xx` errors with Cloud Monitoring and remove all temporary cloud resources cleanly.

### What you will build
* A Python 3.12 HTTP service (`app/main.py`) with `/`, `/healthz`, `/version`, and `/error` endpoints.
* A read-only `.gemini/antigravity-cli/settings.json` policy and `scripts/agy_pr_review.py` wrapper.
* A `cloudbuild.yaml` pipeline feeding a two-stage Cloud Deploy pipeline (`staging` -> `prod`).
* A Cloud Monitoring `5xx` alert policy and an idempotent `scripts/cleanup.sh` script.

### Prerequisites
* A Google Cloud project with Owner or Editor IAM rights and billing enabled.
* `gcloud` CLI authenticated (`gcloud auth login` and `gcloud config set project <PROJECT_ID>`).
* Python 3.12+ with `pytest` and `ruff` for local checks.

Negative : Never run Cloud Run tests with `min-instances > 0` in a shared sandbox project. Keep `autoscaling.knative.dev/minScale: "0"` on both `staging` and `prod`.

## 2. Configure Feature-Branch Rules and Antigravity CLI Guardrails
Duration: 0:05:00

Feature branches prevent unreviewed code from reaching `main`. Headless Antigravity CLI (`agy -p`) reviews pull request diffs in read-only plan mode.

### Clone the reference repository
Clone the `agentic-demos` repository and move into the codelab folder:

```bash
git clone https://github.com/tohweizhong/agentic-demos.git
cd agentic-demos/codelabs/antigravity-cli-cicd-cloudrun
```

### Verify feature-branch naming rules
Run `scripts/check_feature_branch.sh` to enforce `feat/*`, `fix/*`, `chore/*`, or `ci/*` branch names and reject `main` or `master`:

```bash
bash scripts/check_feature_branch.sh main || echo "Blocked main as expected"
bash scripts/check_feature_branch.sh feat/canary-health-route
```

### Guard against silent Antigravity CLI denials
When a restrictive `.gemini/antigravity-cli/settings.json` rule blocks a shell command, `agy -p` can exit `0` with `"status": "SUCCESS"`, a non-empty `denied_actions` list, and an empty `response`.

Inspect `scripts/agy_pr_review.py`:

```bash
python3 - <<'PY'
from scripts.agy_pr_review import validate_agy_envelope
ok, errs = validate_agy_envelope({"status": "SUCCESS", "denied_actions": ["command(git diff)"], "response": ""})
print("Valid:", ok, "Errors:", errs)
PY
```

Positive : Always fail CI when `denied_actions` is non-empty or `response` is blank. Refer to `workflows/feature-branch-ci.yml` for the full GitHub Actions PR workflow.

## 3. Run Local Tests and Static Security Scans
Duration: 0:04:00

Run unit tests, lint checks, and AST secret scans locally before submitting code to Cloud Build.

```bash
pytest -v
ruff check app tests scripts
python3 scripts/static_scan.py .
```

Confirm that all `7` unit tests pass, zero `ruff` findings appear, and the scan prints `Static and secret scan passed with 0 findings.`

Positive : The `app/Dockerfile` runs as non-root user `10001` and uses only the Python 3.12 standard library so container builds stay small and fast.

## 4. Enable APIs, IAM, and Cloud Build CI/CD
Duration: 0:08:00

Enable the required Google Cloud services, create an Artifact Registry repository in `asia-southeast1`, and grant IAM roles to the Cloud Build and Compute service accounts.

```bash
export PROJECT_ID="YOUR_PROJECT_ID"
export REGION="asia-southeast1"
export PROJECT_NUMBER="$(gcloud projects describe "${PROJECT_ID}" --format='value(projectNumber)')"

gcloud services enable \
  artifactregistry.googleapis.com \
  cloudbuild.googleapis.com \
  clouddeploy.googleapis.com \
  containerscanning.googleapis.com \
  monitoring.googleapis.com \
  ondemandscanning.googleapis.com \
  run.googleapis.com \
  --project="${PROJECT_ID}"

gcloud artifacts repositories create antigravity-cicd-repo \
  --repository-format=docker \
  --location="${REGION}" \
  --project="${PROJECT_ID}"
```

### Grant Cloud Build and Cloud Deploy IAM roles
Newer Google Cloud projects execute Cloud Build using `<PROJECT_NUMBER>-compute@developer.gserviceaccount.com` instead of the legacy `@cloudbuild.gserviceaccount.com` identity. Grant deployment and scan roles to the compute service account:

```bash
export COMP_SA="${PROJECT_NUMBER}-compute@developer.gserviceaccount.com"
for role in roles/artifactregistry.writer roles/clouddeploy.releaser \
            roles/clouddeploy.jobRunner roles/run.developer \
            roles/iam.serviceAccountUser roles/ondemandscanning.admin \
            roles/containeranalysis.occurrences.viewer \
            roles/logging.logWriter roles/storage.admin; do
  gcloud projects add-iam-policy-binding "${PROJECT_ID}" \
    --member="serviceAccount:${COMP_SA}" \
    --role="${role}" --quiet
done
```

### Apply Cloud Deploy pipeline and submit v1.0.0
Replace `PROJECT_ID` in a temporary copy of `clouddeploy/targets.yaml`, apply the pipeline and targets, and submit `v1.0.0` via Cloud Build:

```bash
sed "s/PROJECT_ID/${PROJECT_ID}/g" clouddeploy/targets.yaml > /tmp/targets.yaml
gcloud deploy apply --file=clouddeploy/pipeline.yaml --region="${REGION}" --project="${PROJECT_ID}"
gcloud deploy apply --file=/tmp/targets.yaml --region="${REGION}" --project="${PROJECT_ID}"
rm -f /tmp/targets.yaml

gcloud builds submit . \
  --project="${PROJECT_ID}" \
  --region="${REGION}" \
  --config=cloudbuild.yaml \
  --substitutions=_REGION="${REGION}",_AR_REPO=antigravity-cicd-repo,_SERVICE=antigravity-demo-app,_APP_VERSION=v1.0.0,_PIPELINE=antigravity-cloudrun-pipeline,_RELEASE_NAME=rel-v1-0-0
```

Negative : `gcloud artifacts docker images scan` requires the `local-extract` component that `cloud-sdk:slim` omits. `cloudbuild.yaml` instead enables Container Scanning on Artifact Registry and polls `--show-occurrences` until `FINISHED_SUCCESS`, failing on any `CRITICAL` CVE.

## 5. Approve Cloud Deploy and Verify the 20% Cloud Run Canary
Duration: 0:10:00

Cloud Deploy automatically deploys `rel-v1-0-0` to `staging`, then pauses before `prod` because `requireApproval: true` is set on the `prod` target.

### Approve v1.0.0 baseline to production
```bash
gcloud deploy releases promote \
  --delivery-pipeline=antigravity-cloudrun-pipeline \
  --release=rel-v1-0-0 \
  --region="${REGION}" \
  --project="${PROJECT_ID}" \
  --quiet

gcloud deploy rollouts list \
  --delivery-pipeline=antigravity-cloudrun-pipeline \
  --release=rel-v1-0-0 \
  --region="${REGION}" \
  --project="${PROJECT_ID}"

gcloud deploy rollouts approve rel-v1-0-0-to-prod-0001 \
  --delivery-pipeline=antigravity-cloudrun-pipeline \
  --release=rel-v1-0-0 \
  --region="${REGION}" \
  --project="${PROJECT_ID}" \
  --quiet

# First deployment skips canary-20 and waits to advance into stable:
gcloud deploy rollouts advance rel-v1-0-0-to-prod-0001 \
  --phase-id=stable \
  --delivery-pipeline=antigravity-cloudrun-pipeline \
  --release=rel-v1-0-0 \
  --region="${REGION}" \
  --project="${PROJECT_ID}" \
  --quiet
```

When no prior `prod` revision exists, Cloud Deploy skips the canary percentage and deploys `v1.0.0` directly to 100% in the `stable` phase.

### Release v2.0.0 and verify the 20% canary split
Submit `v2.0.0` through Cloud Build, promote to `prod`, and approve the `prod` rollout:

```bash
gcloud builds submit . \
  --project="${PROJECT_ID}" \
  --region="${REGION}" \
  --config=cloudbuild.yaml \
  --substitutions=_REGION="${REGION}",_AR_REPO=antigravity-cicd-repo,_SERVICE=antigravity-demo-app,_APP_VERSION=v2.0.0,_PIPELINE=antigravity-cloudrun-pipeline,_RELEASE_NAME=rel-v2-0-0

gcloud deploy releases promote \
  --delivery-pipeline=antigravity-cloudrun-pipeline \
  --release=rel-v2-0-0 \
  --region="${REGION}" \
  --project="${PROJECT_ID}" \
  --quiet

gcloud deploy rollouts approve rel-v2-0-0-to-prod-0001 \
  --delivery-pipeline=antigravity-cloudrun-pipeline \
  --release=rel-v2-0-0 \
  --region="${REGION}" \
  --project="${PROJECT_ID}" \
  --quiet
```

Once the `canary-20` phase completes, inspect Cloud Run traffic splitting:

```bash
gcloud run services describe antigravity-demo-prod \
  --region="${REGION}" \
  --project="${PROJECT_ID}" \
  --format="table(status.traffic.revisionName,status.traffic.percent)"
```

Confirm that Cloud Run routes `80%` of traffic to the `v1.0.0` revision and `20%` to the `v2.0.0` revision.

## 6. Revert the Canary Rollout and Verify Cloud Monitoring Alerts
Duration: 0:08:00

Create the Cloud Monitoring `5xx` alert policy and verify rolling back the 20% canary to `v1.0.0`.

### Create the Cloud Monitoring 5xx alert policy
```bash
gcloud monitoring policies create \
  --policy-from-file=monitoring/alert-policy.json \
  --project="${PROJECT_ID}"
```

### Revert the 20% canary back to v1.0.0
Cancel the in-progress canary rollout (`rel-v2-0-0-to-prod-0001`) and roll `prod` back to `rel-v1-0-0` using `--starting-phase-id=stable` so traffic returns to 100% `v1.0.0` immediately:

```bash
gcloud deploy rollouts cancel rel-v2-0-0-to-prod-0001 \
  --delivery-pipeline=antigravity-cloudrun-pipeline \
  --release=rel-v2-0-0 \
  --region="${REGION}" \
  --project="${PROJECT_ID}"

gcloud deploy targets rollback prod \
  --delivery-pipeline=antigravity-cloudrun-pipeline \
  --release=rel-v1-0-0 \
  --starting-phase-id=stable \
  --region="${REGION}" \
  --project="${PROJECT_ID}" \
  --quiet

# Because prod sets requireApproval: true, approve the rollback rollout:
gcloud deploy rollouts approve rel-v1-0-0-to-prod-0002 \
  --delivery-pipeline=antigravity-cloudrun-pipeline \
  --release=rel-v1-0-0 \
  --region="${REGION}" \
  --project="${PROJECT_ID}" \
  --quiet
```

Confirm 100% of traffic returned to the `v1.0.0` revision:

```bash
gcloud run services describe antigravity-demo-prod \
  --region="${REGION}" \
  --project="${PROJECT_ID}" \
  --format="table(status.traffic.revisionName,status.traffic.percent)"
```

## 7. Clean Up Temporary Resources & Summary
Duration: 0:03:00

Delete every temporary Cloud Monitoring policy, Cloud Deploy pipeline and target, Cloud Run service, and Artifact Registry repository when verification finishes.

```bash
PROJECT_ID="${PROJECT_ID}" REGION="${REGION}" bash scripts/cleanup.sh
```

Verify that `cleanup.sh` prints zero remaining `antigravity-demo` Cloud Run services, zero `antigravity-cloudrun-pipeline` pipelines, zero `antigravity-cicd-repo` repositories, and zero alert policies.

### Congratulations
You verified a complete DevOps pipeline combining feature-branch gates, headless Antigravity CLI denial checks, Cloud Build tests and vulnerability scans, Cloud Deploy approvals, Cloud Run `20%` canary and rollback, and Cloud Monitoring `5xx` alerting.
