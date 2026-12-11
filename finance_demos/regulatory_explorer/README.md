# Cymbal Bank Regulatory Explorer

Cymbal Bank Regulatory Explorer is a multi-agent compliance application built with Google ADK, Vertex AI Search, and Vertex AI Agent Engine.

It tracks public FINRA regulatory notices, searches internal Cymbal Bank compliance documents, maps rules to policies, detects cross-document conflicts, and writes remediation plans.

All internal bank documents in this folder are synthetic demonstration data for Cymbal Bank.

## Architecture Overview

The root orchestrator (`cymbal_regulatory_explorer`) routes each request to six specialist sub-agents through `AgentTool`.

Built-in grounding tools (`VertexAiSearchTool` and `google_search`) stay isolated on dedicated sub-agents. They never share a sub-agent with custom Python function tools.

```mermaid
flowchart TD
    U[Compliance Officer] --> R[cymbal_regulatory_explorer]
    R --> A1[regulatory_feed_agent<br/>Public FINRA HTML tools]
    R --> A2[policy_retrieval_agent<br/>VertexAiSearchTool only]
    R --> A3[rule_mapping_agent]
    R --> A4[discrepancy_audit_agent]
    R --> A5[remediation_plan_agent]
    R --> A6[web_search_agent<br/>google_search only]

    A3 --> A1
    A3 --> A2
    A4 --> A2
    A5 --> A3
    A5 --> A4
```

| Agent | Role | Tools |
|---|---|---|
| `cymbal_regulatory_explorer` | Routes requests and combines specialist answers | `AgentTool` to all 6 sub-agents |
| `regulatory_feed_agent` | Fetches public FINRA notices and rule summaries | `list_recent_finra_notices`, `get_finra_notice_rules`, `get_finra_rule_summary` |
| `policy_retrieval_agent` | Searches Cymbal Bank internal compliance files | `VertexAiSearchTool` (isolated) |
| `rule_mapping_agent` | Maps FINRA rules to internal Cymbal Bank policies | `AgentTool` to `policy_retrieval_agent` and `regulatory_feed_agent` |
| `discrepancy_audit_agent` | Finds contradictions across Cymbal Bank policies | `AgentTool` to `policy_retrieval_agent` |
| `remediation_plan_agent` | Builds a prioritized Markdown remediation table | `AgentTool` to `rule_mapping_agent` and `discrepancy_audit_agent` |
| `web_search_agent` | Searches public web sources for regulatory news | `google_search` (isolated) |

## Synthetic Compliance Documents

Run `data_gen/generate_compliance_docs.py` to generate six synthetic Cymbal Bank files in `assets/docs/`.

| File | Format | Contents | Deliberate Demo Discrepancy |
|---|---|---|---|
| `Cymbal_Bank_AML_Policy.docx` | DOCX | Four AML pillars, CIP/KYC, SAR/FinCEN rules, 5-year recordkeeping citing FINRA Rules 3310 and 4511 | Authoritative 5-year AML retention rule |
| `Cymbal_Bank_Bylaws.docx` | DOCX | Board committees, Risk and Compliance oversight, officer duties, quarterly audit charter | None |
| `Cymbal_Bank_Code_of_Conduct.docx` | DOCX | Conflicts of interest, MNPI walls, $100 annual gift cap, escalation policy | None |
| `Cymbal_Fee_Schedule.docx` | DOCX | Savings Plus `$300/yr`, Basic Checking `$200/yr`, Thanksgiving promo `$200/yr` (Nov 1-30 2025) | Authoritative `$300/yr` Savings Plus fee |
| `Cymbal_Written_Supervisory_Procedures.pdf` | PDF | FINRA Rule 3110 supervisory system, communications review, AML and fee audit checklists | (1) States a **3-year** AML retention window; (2) cites a **$350** Savings Plus fee |
| `Cymbal_Regulatory_Rule_Index.md` | Markdown | Concise reference for FINRA Rules 3110, 3310, 4511, and CAT reporting obligations | None |

## Quick Start

### 1. Create a Python 3.13 virtual environment

```bash
cd finance_demos/regulatory_explorer
python3.13 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt -r requirements-dev.txt
```

### 2. Generate synthetic compliance documents

```bash
python data_gen/generate_compliance_docs.py
```

### 3. Verify compliance assets

```bash
python scripts/verify_compliance_assets.py
```

Confirm the output ends with `PASS`.

### 4. Load documents into Google Cloud

Set your Google Cloud project ID and project number, then run the setup script.

```bash
export TARGET_PROJECT_ID="{{cloud_project_id}}"
export TARGET_PROJECT_NUMBER="{{cloud_project_number}}"
bash scripts/load_to_gcp.sh
```

Wait 5 to 10 minutes for Vertex AI Search to finish indexing the six uploaded files.

### 5. Configure environment and deploy to Vertex AI Agent Engine

Copy `.env.example` to `.env` and replace all `{{...}}` placeholders with your project values.

```bash
cp .env.example .env
python -m build --wheel --no-isolation
python deploy.py
```

To update an existing Agent Engine deployment after a code change:

```bash
python -m build --wheel --no-isolation
python deploy.py --update_agent="projects/{{cloud_project_number}}/locations/us-central1/reasoningEngines/{{reasoning_engine_id}}"
```

### 6. Register the agent in Gemini Enterprise

Replace the placeholders below with your project, Gemini Enterprise app, and Agent Engine resource values.

```bash
export PROJECT_ID="{{cloud_project_id}}"
export PROJECT_NUMBER="{{cloud_project_number}}"
export APP_ID="{{gemini_enterprise_app_id}}"
export REASONING_ENGINE_RESOURCE="projects/{{cloud_project_number}}/locations/us-central1/reasoningEngines/{{reasoning_engine_id}}"

curl -X POST \
  -H "Authorization: Bearer $(gcloud auth print-access-token)" \
  -H "Content-Type: application/json" \
  -H "X-Goog-User-Project: ${PROJECT_ID}" \
  "https://discoveryengine.googleapis.com/v1alpha/projects/${PROJECT_NUMBER}/locations/global/collections/default_collection/engines/${APP_ID}/assistants/default_assistant/agents" \
  -d "{
    \"displayName\": \"Cymbal Regulatory Explorer\",
    \"description\": \"Tracks public FINRA notices, searches Cymbal Bank compliance policies, audits cross-document conflicts, and builds remediation plans.\",
    \"adk_agent_definition\": {
      \"tool_settings\": {
        \"tool_description\": \"Use for FINRA rule lookups, Cymbal Bank compliance policy retrieval, cross-document discrepancy audits, and remediation planning.\"
      },
      \"provisioned_reasoning_engine\": {
        \"reasoning_engine\": \"${REASONING_ENGINE_RESOURCE}\"
      }
    }
  }"
```

## Example Prompts

Use these prompts in Gemini Enterprise or ADK to test every specialist sub-agent:

1. **Public FINRA feed**: "List the 5 most recent FINRA regulatory notices and show the FINRA rules cited in the first notice."
2. **Policy lookup**: "What are the four AML pillars and SAR reporting timelines in Cymbal Bank AML Policy?"
3. **Rule mapping**: "Map FINRA Rules 3110, 3310, and 4511 to our internal Cymbal Bank compliance documents."
4. **Cross-document discrepancy audit**: "Audit Cymbal Bank Written Supervisory Procedures against the AML Policy and Fee Schedule. List every contradiction."
   - Expected finding 1: `Cymbal_Written_Supervisory_Procedures.pdf` specifies a **3-year** AML recordkeeping window, which contradicts the **5-year** requirement in `Cymbal_Bank_AML_Policy.docx` and FINRA Rule 4511.
   - Expected finding 2: `Cymbal_Written_Supervisory_Procedures.pdf` cites a **$350** Savings Plus annual fee, which contradicts the **$300/yr** fee (and `$200/yr` Nov 1-30 2025 Thanksgiving promo) in `Cymbal_Fee_Schedule.docx`.
5. **Remediation plan**: "Create a prioritized Markdown remediation table for all cross-document discrepancies with accountable owners and verification checks."
6. **Public regulatory news**: "Search recent public FinCEN advisories related to beneficial ownership and AML recordkeeping."

## Teardown

Remove deployed cloud resources when finished:

```bash
export TARGET_PROJECT_ID="{{cloud_project_id}}"
export TARGET_PROJECT_NUMBER="{{cloud_project_number}}"
export REASONING_ENGINE_ID="{{reasoning_engine_id}}"
export DATASTORE_ID="cymbal-compliance-docs"

# 1. Delete the Vertex AI Agent Engine resource
curl -X DELETE \
  -H "Authorization: Bearer $(gcloud auth print-access-token)" \
  "https://us-central1-aiplatform.googleapis.com/v1/projects/${TARGET_PROJECT_NUMBER}/locations/us-central1/reasoningEngines/${REASONING_ENGINE_ID}?force=true"

# 2. Delete the Vertex AI Search datastore
curl -X DELETE \
  -H "Authorization: Bearer $(gcloud auth print-access-token)" \
  -H "X-Goog-User-Project: ${TARGET_PROJECT_ID}" \
  "https://discoveryengine.googleapis.com/v1/projects/${TARGET_PROJECT_ID}/locations/global/collections/default_collection/dataStores/${DATASTORE_ID}"

# 3. Delete the Cloud Storage buckets
gcloud storage rm -r "gs://${TARGET_PROJECT_ID}-compliance-docs"
gcloud storage rm -r "gs://${TARGET_PROJECT_ID}-compliance-deploy"
```
