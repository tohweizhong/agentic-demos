#!/usr/bin/env bash
# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
#
# Provision buckets, IAM roles, and the Vertex AI Search datastore for Cymbal Bank compliance docs.
# Usage:
#   TARGET_PROJECT_ID="your-project-id" TARGET_PROJECT_NUMBER="123456789012" bash scripts/load_to_gcp.sh

set -euo pipefail

: "${TARGET_PROJECT_ID:?Set TARGET_PROJECT_ID before running this script}"
: "${TARGET_PROJECT_NUMBER:?Set TARGET_PROJECT_NUMBER before running this script}"

GCS_REGION="${GCS_REGION:-us-central1}"
DOCS_BUCKET="${DOCS_BUCKET:-${TARGET_PROJECT_ID}-compliance-docs}"
DEPLOY_BUCKET="${DEPLOY_BUCKET:-${TARGET_PROJECT_ID}-compliance-deploy}"
DATASTORE_ID="${DATASTORE_ID:-cymbal-compliance-docs}"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
DOCS_DIR="${ROOT_DIR}/assets/docs"

if [ ! -d "${DOCS_DIR}" ] || [ -z "$(ls -A "${DOCS_DIR}")" ]; then
  echo "ERROR: ${DOCS_DIR} is missing or empty. Run python data_gen/generate_compliance_docs.py first." >&2
  exit 1
fi

echo "=== 1. Enable required Google Cloud APIs on ${TARGET_PROJECT_ID} ==="
gcloud services enable \
  aiplatform.googleapis.com \
  discoveryengine.googleapis.com \
  storage.googleapis.com \
  logging.googleapis.com \
  monitoring.googleapis.com \
  cloudtrace.googleapis.com \
  --project="${TARGET_PROJECT_ID}"

echo "=== 2. Create Cloud Storage buckets and upload compliance documents ==="
for BUCKET in "${DOCS_BUCKET}" "${DEPLOY_BUCKET}"; do
  if ! gcloud storage buckets describe "gs://${BUCKET}" --project="${TARGET_PROJECT_ID}" >/dev/null 2>&1; then
    gcloud storage buckets create "gs://${BUCKET}" \
      --project="${TARGET_PROJECT_ID}" \
      --location="${GCS_REGION}" \
      --uniform-bucket-level-access
  fi
done

gcloud storage cp "${DOCS_DIR}/"* "gs://${DOCS_BUCKET}/docs/"

echo "=== 3. Grant least-privilege IAM roles ==="
RE_SA="service-${TARGET_PROJECT_NUMBER}@gcp-sa-aiplatform-re.iam.gserviceaccount.com"
DE_SA="service-${TARGET_PROJECT_NUMBER}@gcp-sa-discoveryengine.iam.gserviceaccount.com"

gcloud storage buckets add-iam-policy-binding "gs://${DEPLOY_BUCKET}" \
  --member="serviceAccount:${RE_SA}" \
  --role="roles/storage.objectAdmin" >/dev/null

gcloud projects add-iam-policy-binding "${TARGET_PROJECT_ID}" \
  --member="serviceAccount:${RE_SA}" \
  --role="roles/discoveryengine.viewer" \
  --condition=None >/dev/null

gcloud storage buckets add-iam-policy-binding "gs://${DOCS_BUCKET}" \
  --member="serviceAccount:${DE_SA}" \
  --role="roles/storage.objectViewer" >/dev/null

gcloud projects add-iam-policy-binding "${TARGET_PROJECT_ID}" \
  --member="serviceAccount:${DE_SA}" \
  --role="roles/aiplatform.user" \
  --condition=None >/dev/null

echo "=== 4. Create Vertex AI Search datastore ${DATASTORE_ID} and import documents ==="
TOKEN="$(gcloud auth print-access-token)"
DS_URL="https://discoveryengine.googleapis.com/v1/projects/${TARGET_PROJECT_ID}/locations/global/collections/default_collection/dataStores/${DATASTORE_ID}"
HTTP_CODE="$(curl -s -o /dev/null -w "%{http_code}" \
  -H "Authorization: Bearer ${TOKEN}" \
  -H "X-Goog-User-Project: ${TARGET_PROJECT_ID}" \
  "${DS_URL}")"

if [ "${HTTP_CODE}" != "200" ]; then
  curl -sS -X POST \
    -H "Authorization: Bearer ${TOKEN}" \
    -H "Content-Type: application/json" \
    -H "X-Goog-User-Project: ${TARGET_PROJECT_ID}" \
    "https://discoveryengine.googleapis.com/v1/projects/${TARGET_PROJECT_ID}/locations/global/collections/default_collection/dataStores?dataStoreId=${DATASTORE_ID}" \
    -d '{"displayName":"Cymbal Bank Compliance Docs","industryVertical":"GENERIC","solutionTypes":["SOLUTION_TYPE_SEARCH"],"contentConfig":"CONTENT_REQUIRED","documentProcessingConfig":{"defaultParsingConfig":{"layoutParsingConfig":{}},"chunkingConfig":{"layoutBasedChunkingConfig":{"chunkSize":500,"includeAncestorHeadings":true}}}}'
  echo ""
fi

echo "Triggering incremental document import from gs://${DOCS_BUCKET}/docs/* ..."
curl -sS -X POST \
  -H "Authorization: Bearer ${TOKEN}" \
  -H "Content-Type: application/json" \
  -H "X-Goog-User-Project: ${TARGET_PROJECT_ID}" \
  "${DS_URL}/branches/0/documents:import" \
  -d "{\"gcsSource\":{\"inputUris\":[\"gs://${DOCS_BUCKET}/docs/*\"],\"dataSchema\":\"content\"},\"reconciliationMode\":\"INCREMENTAL\"}"
echo ""
echo "=== Setup complete ==="
echo "Set AGENT_DATASTORE_ID=\"projects/${TARGET_PROJECT_NUMBER}/locations/global/collections/default_collection/dataStores/${DATASTORE_ID}\" in .env"
