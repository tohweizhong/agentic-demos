# 🚀 Gemini Enterprise Synthetic Prober (`ge-prober`)

A high-performance, containerized Go synthetic monitoring tool and smoke prober for **Gemini Enterprise (Discovery Engine)** applications and multimodal knowledge bases.

---

## Architecture

### Cloud Deployment and Alerting Flow

`ge-prober` runs as a stateless **Cloud Run Job** triggered by **Cloud Scheduler**, or locally as a Go CLI. The container writes single-line `PROBER_DAILY_SUMMARY` and `PROBER_FAILURE_ALERT` markers to stdout so **Cloud Monitoring** extracts root causes directly into alert emails.

```mermaid
flowchart LR
    sched["Cloud Scheduler (Cron trigger)"] -->|"HTTP POST (OIDC / OAuth)"| job["Cloud Run Job (ge-prober container)"]
    cli["Local CLI (User ADC or token)"] -.->|"Ad-hoc run"| job
    job -->|"v1alpha streamAssist"| ge["Gemini Enterprise (Discovery Engine)"]
    job -->|"Optional LLM judge"| vertex["Vertex AI Gemini"]
    job -->|"Stdout markers"| logs["Cloud Logging (PROBER_DAILY_SUMMARY / PROBER_FAILURE_ALERT)"]
    logs -->|"Log-based filter (failure-only or all)"| mon["Cloud Monitoring Alert Policy"]
    mon -->|"EXTRACT(textPayload)"| email["Email Notification"]
```

### Internal Probe Execution Pipeline

Each run loads settings with 12-factor precedence (`CLI flags > Env vars > .env > config.json > defaults`), executes probes in a concurrent worker pool, and returns exit code `1` on any functional or semantic failure.

```mermaid
flowchart TD
    cfg["config.go (12-factor config loader)"] --> auth["auth.go (ADC, Service Account, or token)"]
    auth --> pool["prober.go (Concurrent worker pool)"]
    pool --> client["client.go (toolsSpec and agentsSpec routing)"]
    client -->|"StreamAssist NDJSON"| eval["prober.go (EvaluateAssertions)"]
    eval -->|"Status, citations, SLOs"| judge["judge.go (Semantic judge check)"]
    judge --> log["logger.go (Trace, JSON report, single-line markers)"]
    log -->|"All passed"| ok["Exit 0"]
    log -->|"Functional or semantic fail"| fail["Exit 1 (Triggers PROBER_FAILURE_ALERT)"]
```

> [!IMPORTANT]
> **Authentication boundary for 3LO federated connectors:** A Cloud Run Job uses its attached IAM Service Account. Service accounts do not hold 3-legged OAuth (3LO) user grants for federated connectors such as Google Drive or Microsoft SharePoint. Use Cloud Run for non-3LO subsystems (Web Search, Deep Research, Gemini Notebook, and ingested data stores), or run locally with user credentials for 3LO federated probes.

## ⭐ Recommended Architecture: Serverless Cloud Run Job with Cloud Scheduler

> [!TIP]
> **Production Best Practice**: Deploying `ge-prober` as a **Google Cloud Run Job** triggered by **Cloud Scheduler** is the **strongly recommended deployment model** for non-3LO workloads.
> - **Zero Server Maintenance**: Purely serverless container execution that scales to zero between runs.
> - **Continuous Proactive Monitoring**: Detects silent backend breakages, connector sync failures, and latency spikes before end-users notice.
> - **Native GCP Security**: Uses Google Cloud Workload Identity / IAM Service Account tokens automatically (no static API keys or long-lived credentials to rotate).

### ⚡ Deployment, Scheduling & Cloud Monitoring Alerting Setup

`deploy_job.sh` provides a fully parameterized, idempotent deployment, scheduler configuration, and Cloud Monitoring alerting workflow for Google Cloud Run, Cloud Scheduler, and Cloud Monitoring.

#### 1. Quick Start (Default Settings: Twice Daily at 09:00 & 17:00 SGT, Alerts to `alerts@example.com`)
```bash
./deploy_job.sh --project="YOUR_GCP_PROJECT_ID" --engine-id="YOUR_ENGINE_ID" --alert-email="YOUR_EMAIL"
```

#### 2. Advanced Parameterized Deployment
Customize your schedule, time zone, dedicated service account, alert recipient, alert mode, and job names via CLI flags or environment variables:
```bash
./deploy_job.sh \
  --project="my-gcp-project" \
  --region="us-central1" \
  --engine-id="my-gemini-app" \
  --location="global" \
  --job-name="ge-prober-daily" \
  --scheduler-name="trigger-ge-prober-daily" \
  --schedule="0 9,17 * * *" \
  --time-zone="Asia/Singapore" \
  --service-account="prober-runner@my-gcp-project.iam.gserviceaccount.com" \
  --alert-email="alerts@example.com" \
  --alert-mode="all" \
  --grant-iam
```

#### 3. Standalone Management Modes
Update individual components without rebuilding containers or redeploying Cloud Run:

```bash
# Update schedule to run every 30 minutes in Singapore Time (SGT, GMT+8)
./deploy_job.sh --only-scheduler --schedule="*/30 * * * *" --time-zone="Asia/Singapore"

# Update or configure only Cloud Monitoring email alerts (all runs vs failure-only)
./deploy_job.sh --only-alerting --alert-email="team-alerts@example.com" --alert-mode="all"

# Dry run / preview planned commands before executing
./deploy_job.sh --dry-run --schedule="0 9,17 * * *" --alert-email="alerts@example.com"
```

#### 4. Deployment Script CLI Flags Reference
| Flag | Short | Env Variable | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `--project` | `-p` | `GCP_PROJECT_ID` | `my-gcp-project` | Target Google Cloud Project ID |
| `--region` | `-r` | `GCP_REGION` | `us-central1` | Cloud Run execution region |
| `--engine-id` | `-e` | `GE_ENGINE_ID` | `my-gemini-app` | Gemini Enterprise Discovery Engine ID |
| `--location` | `-l` | `GE_LOCATION` | `global` | Discovery Engine location |
| `--job-name` | `-j` | `JOB_NAME` | `ge-prober-daily` | Cloud Run Job name |
| `--scheduler-name` | `-n` | `SCHEDULER_JOB_NAME` | `trigger-<JOB_NAME>` | Cloud Scheduler Job name |
| `--schedule` | `-s` | `SCHEDULE_CRON` | `0 9,17 * * *` | Cron schedule expression (twice daily) |
| `--time-zone` | `-z` | `TIME_ZONE` | `Asia/Singapore` | Time zone (e.g. `Asia/Singapore` GMT+8, `UTC`) |
| `--service-account` | `-a` | `SCHEDULER_SA_EMAIL` | Active compute SA | Service account email for Cloud Scheduler invocation |
| `--alert-email` | `-m` | `ALERT_EMAIL` | `alerts@example.com` | Recipient email for Cloud Monitoring alerts |
| `--alert-mode` | | `ALERT_MODE` | `all` | Alert mode: `all` (summary of all runs) or `failure-only` |
| `--grant-iam` | | | `false` | Automatically grant `roles/run.invoker` to the service account |
| `--dry-run` | | | `false` | Print resolved configs and exact `gcloud` commands without executing |
| `--skip-build` | | | `false` | Deploy Cloud Run Job using existing image tag (skips Cloud Build) |
| `--only-scheduler` | | | `false` | Update only Cloud Scheduler trigger (skips build and job deployment) |
| `--only-alerting` | | | `false` | Configure or update Cloud Monitoring Notification Channel & Alert Policy only |
| `--help` | `-h` | | | Show full usage guide and flag descriptions |

#### 5. Automated Email Alerts & Results Breakdown
When configured with `--alert-email="YOUR_EMAIL"` (default: `alerts@example.com`), Cloud Monitoring automatically sends an email report for each scheduled run containing the full pass/fail statistics, total execution time, and per-probe latency breakdown directly in your inbox:

![Cloud Monitoring Alert Policy & Incidents Console](docs/images/cloud_monitoring_policy_details.png)

![Cloud Monitoring Email Notification Sample](docs/images/email_alert_sample.png)

- **Extracted Summary**: The prober emits single-line `PROBER_DAILY_SUMMARY` and `PROBER_FAILURE_ALERT` log entries so Cloud Monitoring extracts pass rates, latencies, and exact failing probe causes into email bodies (`--alert-mode=failure-only` or `--alert-mode=all`).
- **Direct Links**: Includes clickable links to the Cloud Monitoring incident and Logs Explorer for full interactive streaming traces.

#### 6. Cloud Run Job Execution History & Cloud Logging
View historical prober runs, execution durations, pass/fail indicators, and stream assistance trace logs directly in the Cloud Run Console or Cloud Logging:

![Cloud Run Job Execution History & Task Logs](docs/images/cloud_run_job_execution.png)

- **Trigger an on-demand run**:
  ```bash
  gcloud run jobs execute ge-prober-daily --project="YOUR_GCP_PROJECT_ID" --region="us-central1" --wait
  ```
- **View logs in terminal**:
  ```bash
  gcloud logging read "resource.type=cloud_run_job AND resource.labels.job_name=ge-prober-daily" --limit=50 --format="value(textPayload)"
  ```


---

## 💻 Alternative: Local Workstation & Ad-Hoc CLI Testing

For local development or testing without deploying to Cloud Run, `ge-prober` can be run directly on your workstation using any of the following configuration options (resolved via 12-factor precedence: `Flags > Env Vars > .env > config.json > Defaults`):

### Option A: Local `.env` File *(Recommended for Developers)*
Copy [`.env.example`](./.env.example) to `.env`:
```bash
GCP_PROJECT_ID=YOUR_GCP_PROJECT_ID
GE_LOCATION=global
GE_ENGINE_ID=YOUR_GEMINI_ENTERPRISE_ENGINE_ID
GE_DATA_STORE_IDS=datastore_1,datastore_2
GE_MAX_CONCURRENCY=4
```
Run:
```bash
./ge-prober
```

### Option B: Local `config.json` File
Copy [`config.example.json`](./config.example.json) to `config.json`:
```json
{
  "project_id": "YOUR_GCP_PROJECT_ID",
  "location": "global",
  "engine_id": "YOUR_GEMINI_ENTERPRISE_ENGINE_ID",
  "assistant_id": "default_assistant",
  "timeout_seconds": 180,
  "max_concurrency": 4,
  "data_store_ids": [
    "YOUR_DATA_STORE_ID_1",
    "YOUR_DATA_STORE_ID_2"
  ]
}
```
Run:
```bash
./ge-prober
```

### Option C: Direct CLI Flags *(One-Liners & CI/CD)*
```bash
./ge-prober \
  -project="YOUR_GCP_PROJECT_ID" \
  -engine="YOUR_GEMINI_ENTERPRISE_ENGINE_ID" \
  -region="global" \
  -datastores="datastore_1,datastore_2" \
  -concurrency=4
```

#### Complete CLI Flag Reference:
| Flag | Description | Default |
| :--- | :--- | :--- |
| `-project` | Target GCP Project ID | From config / env |
| `-location` / `-region` | Discovery Engine location (`global`, `us`, `eu`, etc.) | `global` |
| `-engine` | Target Gemini Enterprise Engine / App ID | From config / env |
| `-assistant` | Assistant ID | `default_assistant` |
| `-datastores` | Comma-separated list of Data Store IDs | `""` |
| `-concurrency` | Number of concurrent workers | `4` |
| `-timeout` | Per-probe timeout in seconds | `180` |
| `-test-cases` | Path to custom test suite JSON file | `test_cases/smoke_test_cases.json` |
| `-output` | Path to export JSON results report | `smoke_prober_results.json` |
| `-config` | Path to custom JSON configuration file | `config.json` |
| `-token` | GCP Access token override | Automatic ADC / Service Account |

---

## 📝 Customizing & Adding Test Queries

You can easily customize queries or add new test cases in **2 ways**:

### 1. Edit the Default Test Suite
Edit [`test_cases/smoke_test_cases.json`](./test_cases/smoke_test_cases.json) directly.

Each test case adheres to the following structure:
```json
[
  {
    "id": "smoke_m365_sharepoint_01",
    "title": "SharePoint Document Retrieval",
    "subsystem": "sharepoint",
    "query": "Find the workplace policy document in our SharePoint site.",
    "grounding_type": "vertex_ai_search",
    "slo_targets": {
      "max_ttft_ms": 60000.0,
      "max_ttlt_ms": 90000.0
    },
    "assertions": {
      "must_contain_keywords": ["policy", "SharePoint"],
      "forbidden_errors": ["401", "403", "500", "503", "USER_PROJECT_DENIED"],
      "must_have_citations": true
    }
  }
]
```

### 2. Point to a Custom Test Catalog File
Maintain separate test suites (e.g. `prod_queries.json`, `hr_tests.json`) and pass the path using `-test-cases`:

```bash
./ge-prober -test-cases="path/to/custom_queries.json"
```

### 📋 Grounding Type Reference:
| `grounding_type` | Subsystem Targeted | Backend Behavior |
| :--- | :--- | :--- |
| **`vertex_ai_search`** | Enterprise Connectors | Queries attached enterprise data stores (SharePoint, OneDrive, Confluence, Jira, BigQuery) via `vertexAiSearchSpec`. |
| **`google_drive`** | Google Drive Connector | Attaches configured `*drive*` data stores via `vertexAiSearchSpec` (requires 3LO user OAuth). |
| **`deep_research_agent`** | Deep Research Agent | Injects `agentsSpec: { agentSpecs: [{ agentId: "deep_research" }] }` with web grounding for multi-step research plans. |
| **`gemini_notebook`** | Gemini Notebook | Queries the notebook workspace knowledge base directly without external connectors. |
| **`web_search`** | Google Search | Injects `toolsSpec: { webGroundingSpec: {} }` for real-time public web search facts. |

---

## 🔐 Authentication
The prober automatically manages authentication across environments:
1. **Cloud Run / GKE**: Automatically uses the attached Service Account metadata token (requires `roles/discoveryengine.editor` or `roles/discoveryengine.admin`).
2. **Local Workstations**: Automatically uses Application Default Credentials (`gcloud auth application-default login`).
3. **CI/CD / Custom Pipelines**: Pass `$GCP_ACCESS_TOKEN` in the environment or `-token="ya29..."`.

---

## 🧪 End-to-End Testing & Cloud Verification

`ge-prober` includes automated test harnesses for both local Go integration testing and full cloud verification pipelines:

### 1. Local Go E2E Test Suite (Live Discovery Engine API)
Execute the Go E2E test suite against the live Gemini Enterprise backend using local ADC credentials:
```bash
# Via convenience script:
./scripts/test_e2e_local.sh

# Or directly via Go test:
go test -v -tags=e2e -run TestLiveE2E ./...
```

### 2. Automated Cloud Verification Pipeline
Builds the container image via Cloud Build, deploys to Cloud Run, syncs Cloud Scheduler, triggers a live manual execution, and extracts the full execution logs to local audit files:
```bash
# Execute full cloud verification pipeline:
./scripts/e2e_cloud_pipeline.sh

# Target a specific track to save permanent audit log artifact:
./scripts/e2e_cloud_pipeline.sh --track-id="automated_cloud_e2e_pipeline_and_log_artifacts_20260819"

# Preview planned cloud commands (Dry Run):
./scripts/e2e_cloud_pipeline.sh --dry-run
```
Execution logs are stored in:
- `logs/executions/<timestamp>_<execution_id>.log` (local active logs)
- `conductor/tracks/<track_id>/execution.log` (permanent track audit artifacts)

---

## 📊 Sample Execution Output (Verbose Stream Tracing)
```
================================================================================
🚀 GEMINI ENTERPRISE SYNTHETIC SMOKE TEST PROBER (Go)
================================================================================
🎯 Target Project : my-gcp-project
📍 Location / Reg : global
⚙️ Target Engine  : my-gemini-app
📦 Smoke Probes   : 4 test cases
⚡ Concurrency    : 4 parallel workers
🔍 Verbose Stream : true
================================================================================

[4/4] 🔎 [web_search] smoke_web_grounding_04
📜 Query: "What are the latest announced Google Cloud Singapore regional capabilities this year?"
💬 Response:
This year, Google Cloud has officially announced and expanded several key regional capabilities for the **Singapore (SG)** region, focusing on data residency, machine learning compliance, and advanced AI services.
...
### 🇸🇬 Singapore Regional Capabilities Overview
| Capability | Status | Key Features & Support |
| :--- | :--- | :--- |
| **In-Region Data Residency (DRZ)** | **GA (with allowlist)** | Supports at-rest data residency commitments directly within the Singapore (`SG`) region. |
| **In-Region Machine Learning Processing (MLP)** | **GA (with allowlist)** | Ensures that machine learning processing of prompts and responses occurs locally within Singapore boundaries. |
...
✅ Stream Done (TTFT: 16382.9 ms | Total: 16383.0 ms)

[3/4] 🔎 [gemini_notebook] smoke_notebooklm_03
📜 Query: "What is Model Armor's overarching purpose and operational approach to AI protection?"
💬 Response:
...
✅ Stream Done (TTFT: 22491.9 ms | Total: 22492.0 ms)

[1/4] 🔎 [vertex_ai_search] smoke_m365_sharepoint_01
📜 Query: "Find the workplace policy document in our SharePoint site."
💬 Response:
...
*   **[Artificial Intelligence in the Workplace Policy (docx)](https://...)**
...
✅ Stream Done (TTFT: 30318.2 ms | Total: 30318.3 ms)

[2/4] 🔎 [deep_research_agent] smoke_deep_research_02
📜 Query: "Project management methodologies"
💬 Response:
...
✅ Stream Done (TTFT: 39952.7 ms | Total: 39952.7 ms)

================================================================================
📊 TEST SUITE EXECUTION SUMMARY
================================================================================
Total Test Cases     : 4
Functional Pass Rate : 4/4 (100.0%)
SLO Compliance Rate  : 4/4 (100.0%)
Total Run Duration   : 39.95s
Report Exported To   : smoke_prober_results.json
================================================================================
```
