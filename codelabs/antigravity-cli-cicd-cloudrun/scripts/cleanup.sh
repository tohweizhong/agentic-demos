#!/usr/bin/env bash
set -euo pipefail

PROJECT_ID="${PROJECT_ID:-$(gcloud config get-value project 2>/dev/null || true)}"
REGION="${REGION:-asia-southeast1}"
AR_REPO="${AR_REPO:-antigravity-cicd-repo}"
PIPELINE="${PIPELINE:-antigravity-cloudrun-pipeline}"

if [[ -z "${PROJECT_ID}" ]]; then
  echo "ERROR: Set PROJECT_ID before running cleanup.sh." >&2
  exit 1
fi

echo "Cleaning temporary prototype resources in ${PROJECT_ID} (${REGION})..."

# 1. Delete Cloud Monitoring alert policies created by this prototype.
POLICIES=$(gcloud monitoring policies list \
  --project="${PROJECT_ID}" \
  --filter='displayName="Cloud Run 5xx Error Alert - antigravity-demo-prod"' \
  --format="value(name)" 2>/dev/null || true)
for policy in ${POLICIES}; do
  echo "Deleting alert policy: ${policy}"
  gcloud monitoring policies delete "${policy}" --project="${PROJECT_ID}" --quiet || true
done

# 2. Delete Cloud Deploy pipeline (force removes releases and rollouts) and targets.
if gcloud deploy delivery-pipelines describe "${PIPELINE}" \
  --project="${PROJECT_ID}" --region="${REGION}" >/dev/null 2>&1; then
  echo "Deleting Cloud Deploy pipeline: ${PIPELINE}"
  gcloud deploy delivery-pipelines delete "${PIPELINE}" \
    --project="${PROJECT_ID}" --region="${REGION}" --force --quiet || true
fi

for target in staging prod; do
  if gcloud deploy targets describe "${target}" \
    --project="${PROJECT_ID}" --region="${REGION}" >/dev/null 2>&1; then
    echo "Deleting Cloud Deploy target: ${target}"
    gcloud deploy targets delete "${target}" \
      --project="${PROJECT_ID}" --region="${REGION}" --quiet || true
  fi
done

# 3. Delete Cloud Run services in asia-southeast1.
for svc in antigravity-demo-staging antigravity-demo-prod; do
  if gcloud run services describe "${svc}" \
    --project="${PROJECT_ID}" --region="${REGION}" >/dev/null 2>&1; then
    echo "Deleting Cloud Run service: ${svc}"
    gcloud run services delete "${svc}" \
      --project="${PROJECT_ID}" --region="${REGION}" --quiet || true
  fi
done

# 4. Delete Artifact Registry repository in asia-southeast1.
if gcloud artifacts repositories describe "${AR_REPO}" \
  --project="${PROJECT_ID}" --location="${REGION}" >/dev/null 2>&1; then
  echo "Deleting Artifact Registry repository: ${AR_REPO}"
  gcloud artifacts repositories delete "${AR_REPO}" \
    --project="${PROJECT_ID}" --location="${REGION}" --quiet || true
fi

echo "Cleanup complete. Verifying remaining prototype resources..."
gcloud run services list --project="${PROJECT_ID}" --region="${REGION}" --filter="metadata.name~antigravity-demo"
gcloud deploy delivery-pipelines list --project="${PROJECT_ID}" --region="${REGION}" --filter="metadata.name:${PIPELINE}"
gcloud artifacts repositories list --project="${PROJECT_ID}" --location="${REGION}" --filter="name~${AR_REPO}"
gcloud monitoring policies list --project="${PROJECT_ID}" --filter='displayName="Cloud Run 5xx Error Alert - antigravity-demo-prod"'
