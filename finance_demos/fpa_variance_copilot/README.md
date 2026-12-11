# Cymbal Bank FP&A Variance and Forecast Copilot

This multi-agent ADK application runs Financial Planning and Analysis (FP&A) tasks on Google Cloud. It reviews budget variances, explains root causes from memos, audits forecast policies, and runs net interest margin (NIM) stress tests.

## Architecture

- **Orchestrator (`cymbal_fpa_copilot`):** Routes user prompts to six sub-agents through `AgentTool`.
- **`variance_query_agent`:** Runs parameterized BigQuery SQL queries against `gl_actuals_budget`, `revenue_drivers`, and `opex_vendors`.
- **`memo_retrieval_agent`:** Searches Vertex AI Search datastore `cymbal-fpa-docs` for policies, memos, and `Cymbal Fee Schedule.docx`.
- **`policy_variance_agent`:** Audits `Q1_2027_Forecast_Draft_Memo.docx` against approved quarterly opex caps and published fee rates.
- **`scenario_model_agent`:** Calculates NIM, volume, and opex stress impacts from BigQuery baseline earning assets.
- **`macro_context_agent`:** Uses `google_search` to retrieve current central bank policy rates and macro indicators.
- **`cfo_pack_agent`:** Combines BigQuery variances, memo citations, and scenario outputs into a structured CFO brief.

## Synthetic Dataset Summary

One deterministic script (`data_gen/generate_fpa_data.py`) creates every data file, document, and workbook. All figures reconcile with zero delta across CSV tables, BigQuery, PDF memos, DOCX memos, and Excel formulas.

| Asset | Contents |
|---|---|
| `assets/data/gl_actuals_budget.csv` | 672 rows (24 months FY2025–FY2026, 4 business units, 7 P&L accounts) |
| `assets/data/revenue_drivers.csv` | 96 rows (earning assets, NIM bps, loans, deposits, fee accounts, FX) |
| `assets/data/opex_vendors.csv` | 960 rows (vendor and cost-center spend reconciling to GL opex) |
| `assets/data/scenario_inputs.csv` | 4 stress scenarios (`BASE_2027`, `-50 bps NIM`, `+8% Volume`, `+5% SGD`) |
| `assets/docs/` | 5 grounding documents, including `Cymbal Fee Schedule.docx` and Q4/Q1 memos |
| `assets/workbooks/Cymbal_Q4_2026_FPA_Pack.xlsx` | 3-tab workbook (`Summary P&L`, `BU Variance`, `Scenario Inputs`) with live formulas |

## Quick Start

### Step 1: Generate and reconcile synthetic assets locally

Create a Python 3.13 virtual environment. Install runtime and development dependencies from `requirements.txt` and `requirements-dev.txt`. Run the data generator and the local reconciliation check.

```bash
python3.13 -m venv .venv
.venv/bin/pip install -r requirements.txt -r requirements-dev.txt
.venv/bin/python data_gen/generate_fpa_data.py
.venv/bin/python scripts/verify_reconciliation.py
```

### Step 2: Load BigQuery tables and Vertex AI Search documents

Export your target Google Cloud project ID and project number. Run `scripts/load_to_gcp.sh`. The script enables APIs, creates buckets, loads BigQuery tables, grants IAM roles, and imports documents into `cymbal-fpa-docs`. Verify BigQuery row counts and totals after the load completes.

```bash
export TARGET_PROJECT_ID="your-project-id"
export TARGET_PROJECT_NUMBER="123456789012"

bash scripts/load_to_gcp.sh
.venv/bin/python scripts/verify_reconciliation.py --project "${TARGET_PROJECT_ID}"
```

### Step 3: Build the wheel and deploy to Agent Engine

Copy `.env.example` to `.env`. Enter your project values in `.env`. Never commit `.env` to Git. Build the Python wheel. Deploy the agent to Vertex AI Agent Engine. Record the returned `<REASONING_ENGINE_ID>` for Step 4.

```bash
cp .env.example .env
# Edit .env with your target project values.
.venv/bin/python -m build --wheel --no-isolation
.venv/bin/python deploy.py
```

### Step 4: Create a Gemini Enterprise app and register the Agent Engine

If you already have a Gemini Enterprise app, skip the app creation call and use your existing `<ENGINE_ID>`. Otherwise, create a new Gemini Enterprise app attached to datastore `cymbal-fpa-docs`.

```bash
export ENGINE_ID="<ENGINE_ID>"
export REASONING_ENGINE_ID="<REASONING_ENGINE_ID>"
export TOKEN="$(gcloud auth print-access-token)"

# Optional: create a new Gemini Enterprise app (skip if using an existing app).
curl -sS -X POST \
  -H "Authorization: Bearer ${TOKEN}" \
  -H "Content-Type: application/json" \
  -H "X-Goog-User-Project: ${TARGET_PROJECT_ID}" \
  "https://discoveryengine.googleapis.com/v1alpha/projects/${TARGET_PROJECT_ID}/locations/global/collections/default_collection/engines?engineId=${ENGINE_ID}" \
  -d '{
    "displayName": "Cymbal Bank FP&A App",
    "solutionType": "SOLUTION_TYPE_SEARCH",
    "appType": "APP_TYPE_INTRANET",
    "industryVertical": "GENERIC",
    "dataStoreIds": ["cymbal-fpa-docs"],
    "searchEngineConfig": {
      "searchTier": "SEARCH_TIER_ENTERPRISE",
      "searchAddOns": ["SEARCH_ADD_ON_LLM"]
    }
  }'
```

Register the deployed Agent Engine under the app default assistant. Record the returned `<AGENT_ID>` from the response `name` field for teardown.

```bash
curl -sS -X POST \
  -H "Authorization: Bearer ${TOKEN}" \
  -H "Content-Type: application/json" \
  -H "X-Goog-User-Project: ${TARGET_PROJECT_ID}" \
  "https://discoveryengine.googleapis.com/v1alpha/projects/${TARGET_PROJECT_ID}/locations/global/collections/default_collection/engines/${ENGINE_ID}/assistants/default_assistant/agents" \
  -d "{
    \"displayName\": \"Cymbal FP&A Variance Copilot\",
    \"description\": \"Analyze Cymbal Bank budget variances in BigQuery, explain root causes from internal memos, audit forecast policies, and simulate NIM scenarios.\",
    \"adkAgentDefinition\": {
      \"toolSettings\": {
        \"toolDescription\": \"Use this agent for Cymbal Bank FP&A variance analysis, opex root-cause retrieval, Q1 forecast policy audits, NIM stress tests, and CFO briefs.\"
      },
      \"provisionedReasoningEngine\": {
        \"reasoningEngine\": \"projects/${TARGET_PROJECT_NUMBER}/locations/us-central1/reasoningEngines/${REASONING_ENGINE_ID}\"
      }
    }
  }"
```

### Step 5: Teardown

Delete resources in dependency order. Delete the Gemini Enterprise app before you delete the attached Vertex AI Search datastore. Skip deleting the Gemini Enterprise app if you registered into a shared app.

```bash
export TARGET_PROJECT_ID="your-project-id"
export TARGET_PROJECT_NUMBER="123456789012"
export ENGINE_ID="<ENGINE_ID>"
export AGENT_ID="<AGENT_ID>"
export REASONING_ENGINE_ID="<REASONING_ENGINE_ID>"
export TOKEN="$(gcloud auth print-access-token)"

# 1. Delete the registered agent from Gemini Enterprise.
curl -sS -X DELETE \
  -H "Authorization: Bearer ${TOKEN}" \
  -H "X-Goog-User-Project: ${TARGET_PROJECT_ID}" \
  "https://discoveryengine.googleapis.com/v1alpha/projects/${TARGET_PROJECT_ID}/locations/global/collections/default_collection/engines/${ENGINE_ID}/assistants/default_assistant/agents/${AGENT_ID}"

# 2. Delete the Gemini Enterprise app (only if created for this demo).
curl -sS -X DELETE \
  -H "Authorization: Bearer ${TOKEN}" \
  -H "X-Goog-User-Project: ${TARGET_PROJECT_ID}" \
  "https://discoveryengine.googleapis.com/v1alpha/projects/${TARGET_PROJECT_ID}/locations/global/collections/default_collection/engines/${ENGINE_ID}"

# 3. Delete the Vertex AI Search datastore (run after app deletion completes).
curl -sS -X DELETE \
  -H "Authorization: Bearer ${TOKEN}" \
  -H "X-Goog-User-Project: ${TARGET_PROJECT_ID}" \
  "https://discoveryengine.googleapis.com/v1alpha/projects/${TARGET_PROJECT_ID}/locations/global/collections/default_collection/dataStores/cymbal-fpa-docs"

# 4. Delete the Vertex AI Agent Engine deployment.
curl -sS -X DELETE \
  -H "Authorization: Bearer ${TOKEN}" \
  -H "X-Goog-User-Project: ${TARGET_PROJECT_ID}" \
  "https://us-central1-aiplatform.googleapis.com/v1beta1/projects/${TARGET_PROJECT_ID}/locations/us-central1/reasoningEngines/${REASONING_ENGINE_ID}?force=true"

# 5. Delete the BigQuery dataset and tables.
bq rm -r -f -d "${TARGET_PROJECT_ID}:cymbal_fpa_2026"

# 6. Delete the Cloud Storage buckets.
gcloud storage rm -r \
  "gs://${TARGET_PROJECT_ID}-fpa-docs" \
  "gs://${TARGET_PROJECT_ID}-fpa-deploy"

# 7. Remove project-level IAM bindings added by scripts/load_to_gcp.sh.
RE_SA="service-${TARGET_PROJECT_NUMBER}@gcp-sa-aiplatform-re.iam.gserviceaccount.com"
DE_SA="service-${TARGET_PROJECT_NUMBER}@gcp-sa-discoveryengine.iam.gserviceaccount.com"

gcloud projects remove-iam-policy-binding "${TARGET_PROJECT_ID}" \
  --member="serviceAccount:${RE_SA}" \
  --role="roles/discoveryengine.viewer"

gcloud projects remove-iam-policy-binding "${TARGET_PROJECT_ID}" \
  --member="serviceAccount:${RE_SA}" \
  --role="roles/bigquery.jobUser"

gcloud projects remove-iam-policy-binding "${TARGET_PROJECT_ID}" \
  --member="serviceAccount:${DE_SA}" \
  --role="roles/aiplatform.user"
```

## Example Prompts

1. Compare Q4 2026 actual revenue and opex against budget by business unit and list variances above 5 percent.
2. Explain why Commercial Banking opex exceeded budget using internal memos.
3. Audit `Q1_2027_Forecast_Draft_Memo.docx` for conflicts with budget caps and `Cymbal Fee Schedule.docx`.
4. Simulate a 50 bps drop in net interest margin and draft a CFO variance brief with actions.
