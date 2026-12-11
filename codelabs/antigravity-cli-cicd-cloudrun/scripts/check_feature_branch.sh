#!/usr/bin/env bash
set -euo pipefail

BRANCH="${1:-$(git rev-parse --abbrev-ref HEAD)}"

if [[ "${BRANCH}" == "main" || "${BRANCH}" == "master" ]]; then
  echo "ERROR: Direct commits or pushes to '${BRANCH}' are forbidden. Use feat/<slug> or fix/<slug>." >&2
  exit 1
fi

if [[ ! "${BRANCH}" =~ ^(feat|fix|chore|ci)/[a-z0-9][a-z0-9._-]{1,60}$ ]]; then
  echo "ERROR: Branch '${BRANCH}' must match ^(feat|fix|chore|ci)/[a-z0-9][a-z0-9._-]{1,60}$." >&2
  exit 1
fi

echo "Feature branch check passed: ${BRANCH}"
