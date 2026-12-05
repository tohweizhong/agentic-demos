# Antigravity Weekly Pooled Quota Monitor

This script checks Gemini Enterprise and Google Antigravity weekly pooled quota usage for a Google Cloud project. It queries the Cloud Monitoring `timeSeries` API for `discoveryengine.googleapis.com` and prints a summary.

The script only reads monitoring data. It does not change any project configuration or quota.

## Weighted Token Units

Weighted Token Units (WTUs) normalize token consumption across models to a baseline of $2.00 per 1 million tokens.

The script reads two Cloud Monitoring streams over a 7-day lookback window:

* `net_usage`: WTUs consumed in the active 7-day window, plus the window start timestamp.
* `limit`: Effective weekly WTU pool limit for the project, tier, and region.

From these values, the script calculates remaining WTUs, utilization percentage, pool status, and the next reset time (`window_start_time + 7 days`).

## Prerequisites

* [Google Cloud CLI](https://cloud.google.com/sdk/docs/install) (`gcloud`), `curl`, and `jq`.
* Application Default Credentials configured with `gcloud auth application-default login`.
* Read access to Cloud Monitoring time series on the target project (`monitoring.timeSeries.list`), for example `roles/monitoring.viewer` or `roles/discoveryengine.agentspaceAdmin`.

## Usage

Make the script executable and run it with your project ID:

```bash
chmod +x agy_quota_monitor.sh
./agy_quota_monitor.sh <PROJECT_ID> [REGION] [TIER]
```

You can also download the script directly:

```bash
curl -sO https://raw.githubusercontent.com/tohweizhong/agentic-demos/main/ge_utils/ge_agy_quota_monitor/agy_quota_monitor.sh
chmod +x agy_quota_monitor.sh
```

### Parameters

| Argument | Environment Variable | Default | Allowed Values |
|---|---|---|---|
| `PROJECT_ID` | `PROJECT` | Active `gcloud` project | Any Google Cloud project ID |
| `REGION` | `REGION` | `global` | `global`, `us`, `eu` |
| `TIER` | `TIER` | `enterprise_standard` | `enterprise_standard`, `enterprise_plus`, `business`, `consumption_only` |

Command-line arguments take precedence over environment variables.

### Examples

Check the default `global` region and `enterprise_standard` tier:

```bash
./agy_quota_monitor.sh my-gcp-project
```

Check `enterprise_plus` usage in the `us` region:

```bash
./agy_quota_monitor.sh my-gcp-project us enterprise_plus
```

Use environment variables instead of positional arguments:

```bash
PROJECT=my-gcp-project REGION=global TIER=enterprise_standard ./agy_quota_monitor.sh
```

## Status Values

| Status | Meaning |
|---|---|
| `OK` | Utilization is below 80 percent of the weekly pool. |
| `WARNING` | Utilization is 80 percent or higher. |
| `EXHAUSTED` | Weekly pool usage reached 100 percent or higher. |
| `IDLE` | No usage samples exist in the last 7 days. |
| `RESET / IDLE` | The last 7-day window expired. The next request starts a new window. |
| `UNLIMITED` | Pay-as-you-go or consumption mode with no fixed weekly ceiling (`-1`). |
| `NO LIMIT DATA` | Cloud Monitoring returned no limit series. Verify project, tier, region, and active licenses. |
