#!/usr/bin/env bash
# Copyright 2026 Google LLC
#
# Load synthetic Cymbal Bank FP&A tables into BigQuery and documents into Vertex AI Search.
# Usage:
#   TARGET_PROJECT_ID="your-project-id" TARGET_PROJECT_NUMBER="123456789012" bash scripts/load_to_gcp.sh

set -euo pipefail

: "${TARGET_PROJECT_ID:?Set TARGET_PROJECT_ID before running this script}"
: "${TARGET_PROJECT_NUMBER:?Set TARGET_PROJECT_NUMBER before running this script}"

BQ_DATASET="${BQ_DATASET:-cymbal_fpa_2026}"
BQ_LOCATION="${BQ_LOCATION:-US}"
GCS_REGION="${GCS_REGION:-us-central1}"
DOCS_BUCKET="${DOCS_BUCKET:-${TARGET_PROJECT_ID}-fpa-docs}"
DEPLOY_BUCKET="${DEPLOY_BUCKET:-${TARGET_PROJECT_ID}-fpa-deploy}"
DATASTORE_ID="${DATASTORE_ID:-cymbal-fpa-docs}"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
DATA_DIR="${ROOT_DIR}/assets/data"
DOCS_DIR="${ROOT_DIR}/assets/docs"

echo "=== 1. Enable required APIs on ${TARGET_PROJECT_ID} ==="
gcloud services enable \
  aiplatform.googleapis.com \
  bigquery.googleapis.com \
  discoveryengine.googleapis.com \
  storage.googleapis.com \
  logging.googleapis.com \
  monitoring.googleapis.com \
  cloudtrace.googleapis.com \
  --project="${TARGET_PROJECT_ID}"

echo "=== 2. Create BigQuery dataset ${BQ_DATASET} (${BQ_LOCATION}) and load tables ==="
if ! bq --project_id="${TARGET_PROJECT_ID}" show "${BQ_DATASET}" >/dev/null 2>&1; then
  bq --project_id="${TARGET_PROJECT_ID}" mk --location="${BQ_LOCATION}" --dataset "${TARGET_PROJECT_ID}:${BQ_DATASET}"
fi

bq --project_id="${TARGET_PROJECT_ID}" load --replace --source_format=CSV --skip_leading_rows=1 \
  "${BQ_DATASET}.gl_actuals_budget" \
  "${DATA_DIR}/gl_actuals_budget.csv" \
  "month:DATE,quarter:STRING,fiscal_year:INT64,business_unit:STRING,account_type:STRING,account_name:STRING,actual_usd:FLOAT64,budget_usd:FLOAT64,forecast_usd:FLOAT64,variance_usd:FLOAT64,variance_pct:FLOAT64"

bq --project_id="${TARGET_PROJECT_ID}" load --replace --source_format=CSV --skip_leading_rows=1 \
  "${BQ_DATASET}.revenue_drivers" \
  "${DATA_DIR}/revenue_drivers.csv" \
  "month:DATE,quarter:STRING,fiscal_year:INT64,business_unit:STRING,avg_earning_assets_usd:FLOAT64,nim_bps_budget:FLOAT64,nim_bps_actual:FLOAT64,loan_volume_usd:FLOAT64,deposit_volume_usd:FLOAT64,savings_plus_accounts:INT64,basic_checking_accounts:INT64,savings_plus_annual_fee_usd:FLOAT64,basic_checking_annual_fee_usd:FLOAT64,fx_usd_sgd_budget:FLOAT64,fx_usd_sgd_actual:FLOAT64"

bq --project_id="${TARGET_PROJECT_ID}" load --replace --source_format=CSV --skip_leading_rows=1 \
  "${BQ_DATASET}.opex_vendors" \
  "${DATA_DIR}/opex_vendors.csv" \
  "month:DATE,quarter:STRING,fiscal_year:INT64,business_unit:STRING,cost_center:STRING,account_name:STRING,vendor_name:STRING,actual_usd:FLOAT64,budget_usd:FLOAT64,forecast_usd:FLOAT64,variance_usd:FLOAT64,variance_note:STRING"

bq --project_id="${TARGET_PROJECT_ID}" load --replace --source_format=CSV --skip_leading_rows=1 \
  "${BQ_DATASET}.scenario_inputs" \
  "${DATA_DIR}/scenario_inputs.csv" \
  "scenario_id:STRING,scenario_name:STRING,nim_shock_bps:FLOAT64,volume_shock_pct:FLOAT64,opex_shock_pct:FLOAT64,fx_usd_sgd_shock_pct:FLOAT64,description:STRING"

echo "=== 3. Create Cloud Storage buckets and upload FP&A documents ==="
for BUCKET in "${DOCS_BUCKET}" "${DEPLOY_BUCKET}"; do
  if ! gcloud storage buckets describe "gs://${BUCKET}" --project="${TARGET_PROJECT_ID}" >/dev/null 2>&1; then
    gcloud storage buckets create "gs://${BUCKET}" \
      --project="${TARGET_PROJECT_ID}" \
      --location="${GCS_REGION}" \
      --uniform-bucket-level-access
  fi
done

gcloud storage cp "${DOCS_DIR}/"* "gs://${DOCS_BUCKET}/docs/"

echo "=== 4. Grant least-privilege IAM roles to Reasoning Engine and Discovery Engine service agents ==="
RE_SA="service-${TARGET_PROJECT_NUMBER}@gcp-sa-aiplatform-re.iam.gserviceaccount.com"
DE_SA="service-${TARGET_PROJECT_NUMBER}@gcp-sa-discoveryengine.iam.gserviceaccount.com"

gcloud storage buckets add-iam-policy-binding "gs://${DEPLOY_BUCKET}" \
  --member="serviceAccount:${RE_SA}" \
  --role="roles/storage.objectAdmin" >/dev/null

gcloud projects add-iam-policy-binding "${TARGET_PROJECT_ID}" \
  --member="serviceAccount:${RE_SA}" \
  --role="roles/discoveryengine.viewer" --condition=None >/dev/null

gcloud projects add-iam-policy-binding "${TARGET_PROJECT_ID}" \
  --member="serviceAccount:${RE_SA}" \
  --role="roles/bigquery.jobUser" --condition=None >/dev/null

gcloud projects add-iam-policy-binding "${TARGET_PROJECT_ID}" \
  --member="serviceAccount:${DE_SA}" \
  --role="roles/aiplatform.user" --condition=None >/dev/null

# Dataset-level roles/bigquery.dataViewer for RE_SA on BQ_DATASET.
python3 - "${TARGET_PROJECT_ID}" "${BQ_DATASET}" "${RE_SA}" <<'PY'
import json, os, subprocess, sys, tempfile
project, dataset, sa = sys.argv[1], sys.argv[2], sys.argv[3]
raw = subprocess.check_output(["bq", f"--project_id={project}", "show", "--format=prettyjson", f"{project}:{dataset}"], text=True)
meta = json.loads(raw)
access = meta.get("access", [])
entry = {"role": "roles/bigquery.dataViewer", "userByEmail": sa}
if entry not in access:
    access.append(entry)
    meta["access"] = access
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as tmp:
        json.dump(meta, tmp)
        tmp_path = tmp.name
    try:
        subprocess.check_call(["bq", f"--project_id={project}", "update", "--source", tmp_path, f"{project}:{dataset}"])
    finally:
        os.unlink(tmp_path)
    print(f"Granted roles/bigquery.dataViewer on {dataset} to {sa}")
else:
    print(f"roles/bigquery.dataViewer on {dataset} already present for {sa}")
PY

echo "=== 5. Create Vertex AI Search datastore ${DATASTORE_ID} and import documents ==="
TOKEN="$(gcloud auth print-access-token)"
DS_URL="https://discoveryengine.googleapis.com/v1/projects/${TARGET_PROJECT_ID}/locations/global/collections/default_collection/dataStores/${DATASTORE_ID}"
HTTP_CODE="$(curl -s -o /dev/null -w "%{http_code}" -H "Authorization: Bearer ${TOKEN}" -H "X-Goog-User-Project: ${TARGET_PROJECT_ID}" "${DS_URL}")"

if [ "${HTTP_CODE}" != "200" ]; then
  curl -sS -X POST \
    -H "Authorization: Bearer ${TOKEN}" \
    -H "Content-Type: application/json" \
    -H "X-Goog-User-Project: ${TARGET_PROJECT_ID}" \
    "https://discoveryengine.googleapis.com/v1/projects/${TARGET_PROJECT_ID}/locations/global/collections/default_collection/dataStores?dataStoreId=${DATASTORE_ID}" \
    -d '{"displayName":"Cymbal Bank FP&A Docs","industryVertical":"GENERIC","solutionTypes":["SOLUTION_TYPE_SEARCH"],"contentConfig":"CONTENT_REQUIRED","documentProcessingConfig":{"defaultParsingConfig":{"layoutParsingConfig":{}},"chunkingConfig":{"layoutBasedChunkingConfig":{"chunkSize":500,"includeAncestorHeadings":true}}}}'
  echo ""
fi

echo "Triggering document import from gs://${DOCS_BUCKET}/docs/* ..."
curl -sS -X POST \
  -H "Authorization: Bearer ${TOKEN}" \
  -H "Content-Type: application/json" \
  -H "X-Goog-User-Project: ${TARGET_PROJECT_ID}" \
  "${DS_URL}/branches/0/documents:import" \
  -d "{\"gcsSource\":{\"inputUris\":[\"gs://${DOCS_BUCKET}/docs/*\"],\"dataSchema\":\"content\"},\"reconciliationMode\":\"INCREMENTAL\"}"
echo ""
echo "=== Data load complete ==="
