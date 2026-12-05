#!/usr/bin/env bash
# Check Gemini Enterprise / Google Antigravity weekly pooled Weighted Token Unit (WTU)
# quota usage from Cloud Monitoring.
#
# Weighted Token Units (WTUs) normalize token consumption to a $2.00 per 1M tokens baseline.
# This script only reads Cloud Monitoring time series. It does not modify any resources.
#
# Required IAM role on the target project:
#   roles/monitoring.viewer (or roles/discoveryengine.agentspaceAdmin)
#
# Usage:
#   ./agy_quota_monitor.sh [PROJECT_ID] [REGION] [TIER]
#
# Arguments (optional; override PROJECT, REGION, TIER environment variables):
#   PROJECT_ID  Google Cloud project ID. Default: $PROJECT or active gcloud project.
#   REGION      Regional location: global, us, or eu. Default: global.
#   TIER        Quota tier: enterprise_standard, enterprise_plus, business, or
#               consumption_only. Default: enterprise_standard.
set -euo pipefail

usage() {
  cat <<EOF
Usage: $(basename "$0") [PROJECT_ID] [REGION] [TIER]

Check weekly pooled Weighted Token Unit (WTU) quota usage from Cloud Monitoring.

Arguments:
  PROJECT_ID  Google Cloud project ID (default: \$PROJECT or active gcloud project)
  REGION      Regional location: global, us, or eu (default: global)
  TIER        Tier: enterprise_standard, enterprise_plus, business, or consumption_only
              (default: enterprise_standard)

Environment variables:
  PROJECT     Default project ID when PROJECT_ID argument is omitted
  REGION      Default region when REGION argument is omitted
  TIER        Default tier when TIER argument is omitted
EOF
}

if [[ "${1:-}" == "-h" || "${1:-}" == "--help" ]]; then
  usage
  exit 0
fi

if [[ "$#" -gt 3 ]]; then
  echo "Error: expected at most 3 arguments." >&2
  usage >&2
  exit 1
fi

for cmd in gcloud curl jq; do
  if ! command -v "$cmd" >/dev/null 2>&1; then
    echo "Error: required command '$cmd' is not installed." >&2
    exit 1
  fi
done

PROJECT="${1:-${PROJECT:-}}"
REGION="${2:-${REGION:-global}}"
TIER="${3:-${TIER:-enterprise_standard}}"

if [[ -z "$PROJECT" ]]; then
  PROJECT="$(gcloud config get-value project 2>/dev/null || true)"
fi

if [[ -z "$PROJECT" || "$PROJECT" == "(unset)" ]]; then
  echo "Error: PROJECT_ID is required. Pass it as argument 1, set PROJECT, or run 'gcloud config set project <PROJECT_ID>'." >&2
  exit 1
fi

SVC="discoveryengine.googleapis.com"
METRIC_BASE="agentic_wtu_tier_${TIER}_pp_weekly_regional"

if ! TOKEN="$(gcloud auth application-default print-access-token 2>/dev/null)" || [[ -z "$TOKEN" ]]; then
  echo "Error: failed to obtain an Application Default Credentials token." >&2
  echo "Run 'gcloud auth application-default login' and try again." >&2
  exit 1
fi

if ! START_TIME="$(date -u -d '-7 days' +%Y-%m-%dT%H:%M:%SZ 2>/dev/null)"; then
  START_TIME="$(date -u -v-7d +%Y-%m-%dT%H:%M:%SZ)"
fi
END_TIME="$(date -u +%Y-%m-%dT%H:%M:%SZ)"

fetch_ts() {
  local stream="$1"
  curl -sS -G --max-time 120 \
    -H "Authorization: Bearer ${TOKEN}" \
    -H "X-Goog-User-Project: ${PROJECT}" \
    --data-urlencode "filter=metric.type=\"${SVC}/quota/ratev2/${METRIC_BASE}/${stream}\" AND metric.labels.regional_location=\"${REGION}\"" \
    --data-urlencode "interval.startTime=${START_TIME}" \
    --data-urlencode "interval.endTime=${END_TIME}" \
    "https://monitoring.googleapis.com/v3/projects/${PROJECT}/timeSeries"
}

USAGE_JSON="$(fetch_ts net_usage)"
LIMIT_JSON="$(fetch_ts limit)"

jq -rn \
  --arg project "$PROJECT" \
  --arg region "$REGION" \
  --arg tier "$TIER" \
  --argjson u "$USAGE_JSON" \
  --argjson l "$LIMIT_JSON" '
def comma:
  (if . < 0 then "-" else "" end) as $sign
  | (if . < 0 then -. else . end)
  | tostring | split(".")
  | (.[0] | gsub("(?<d>[0-9])(?=(?:[0-9]{3})+$)"; "\(.d),")) as $int
  | $sign + $int + (if length > 1 then "." + .[1] else "" end);

def fmt_dur:
  (. / 86400 | floor) as $d
  | ((. % 86400) / 3600 | floor) as $h
  | ((. % 3600) / 60 | floor) as $m
  | "\($d)d \($h)h \($m)m";

def pct($num; $den):
  (($num * 10000 / $den) | round / 100 | tostring) + "%";

if ($u.error // $l.error) then
  "ERROR querying Cloud Monitoring API:",
  (if $u.error then "  net_usage: \($u.error.code) \($u.error.message)" else empty end),
  (if $l.error then "  limit:     \($l.error.code) \($l.error.message)" else empty end)
else
  (now | floor) as $now
  | (($u.timeSeries // []) | sort_by(.metric.labels.window_start_time // "0" | tonumber) | last) as $us
  | (($l.timeSeries // []) | sort_by(.points[0].interval.endTime // "") | last) as $ls
  | ($us.points[0].value.int64Value // null | if . then tonumber else null end) as $raw_used
  | ($ls.points[0].value.int64Value // null | if . then tonumber else null end) as $lim
  | ($us.metric.labels.window_start_time // null | if . then tonumber else null end) as $wstart
  | (if $wstart then $wstart + 604800 else null end) as $wreset
  | ($wreset != null and $wreset <= $now) as $expired
  | (if $expired then 0 else $raw_used end) as $used
  | (if ($used != null and $lim != null and $lim > 0) then ([$lim - $used, 0] | max) else null end) as $rem
  | (
      if $lim == null then "NO LIMIT DATA (verify tier, region, or active licenses)"
      elif $lim < 0 then "UNLIMITED (PAYG / Consumption)"
      elif $raw_used == null then "IDLE (no usage recorded in last 7 days)"
      elif $expired then "RESET / IDLE (last 7d window expired; next request starts a new window)"
      elif $used >= $lim then "EXHAUSTED (100%+ of weekly pool used)"
      elif ($used / $lim) >= 0.8 then "WARNING (>=80% of weekly pool used)"
      else "OK"
      end
    ) as $status
  | "==================================================================",
    "Gemini Enterprise Weekly Pooled WTU Quota Summary",
    "==================================================================",
    "  Project        : \($ls.resource.labels.project_id // $us.resource.labels.project_id // $project)",
    "  Tier           : \($tier) (per-project weekly pool)",
    "  Region         : \($ls.metric.labels.regional_location // $us.metric.labels.regional_location // $region)",
    "  Limit Name     : \($ls.metric.labels.limit_name // $us.metric.labels.limit_name // "N/A")",
    "  Status         : \($status)",
    "------------------------------------------------------------------",
    "  Used (WTUs)    : \(if $expired then "0 active (prior window ended at \($raw_used | comma))" elif $used != null then ($used | comma) else "0 (no samples in last 7d)" end)",
    "  Limit (WTUs)   : \(if $lim == null then "N/A" elif $lim < 0 then "Unlimited (-1)" else ($lim | comma) end)",
    "  Remaining      : \(if $rem != null then ($rem | comma) + " WTUs" elif ($lim != null and $lim < 0) then "Unlimited" else "N/A" end)",
    "  Utilization    : \(if ($used != null and $lim != null and $lim > 0) then pct($used; $lim) else "N/A" end)",
    "------------------------------------------------------------------",
    "  Window Start   : \(if $wstart then ($wstart | todate) + " (UTC)" else "N/A" end)",
    "  Window Resets  : \(if $wreset == null then "N/A" elif $expired then ($wreset | todate) + " (UTC)  [expired]" else ($wreset | todate) + " (UTC)  [in \((($wreset - $now) | fmt_dur))]" end)",
    "  Last Sample    : \($us.points[0].interval.endTime // $ls.points[0].interval.endTime // "N/A")",
    (if (($u.timeSeries // []) | length) > 1 then
      "  Note           : \((($u.timeSeries // []) | length)) weekly windows found in 7d lookback; showing newest."
     else empty end),
    "=================================================================="
end
'
