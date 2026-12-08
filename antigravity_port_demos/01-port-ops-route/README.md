# Act 1: Cymbal Port Yard Route Optimization

Synthetic maritime port operations demo for Google Antigravity.

## Data Sources

- **Live mode:** Query `berth_schedule` (8 vessels, 39,000 TEUs) and `yard_moves` (20 AGV moves, 601.4 baseline minutes) in your Databricks Serverless SQL warehouse using the Databricks CLI.
- **Offline fallback:** `backup_berth_schedule.csv` and `backup_yard_moves.csv` hold the exact same rows for offline demos.

## Setup

1. Copy `.env.example` to `.env` and fill in your Databricks host, warehouse ID, and schema.
2. Run `databricks auth login --host "$DATABRICKS_HOST"`.
3. Open this folder as a Project in Antigravity and ask the agent to query the live tables, optimize AGV routing in Python, and render the interactive HTML terminal map with native `generative_ui` (inline widget and side-pane artifact).
