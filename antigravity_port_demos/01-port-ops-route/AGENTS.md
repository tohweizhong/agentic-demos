# Project Guidance: Port Operations Route Optimization

Follow these rules for fast, reliable execution in this project:

1. **Databricks SQL shortcut:** Read `DATABRICKS_HOST`, `DATABRICKS_WAREHOUSE_ID`, and `DATABRICKS_SCHEMA` from `.env`. Query tables directly with one `databricks` CLI call:
   ```bash
   databricks --host "$DATABRICKS_HOST" api post /api/2.0/sql/statements --json "{\"warehouse_id\":\"$DATABRICKS_WAREHOUSE_ID\",\"statement\":\"SELECT * FROM ${DATABRICKS_SCHEMA}.berth_schedule\",\"wait_timeout\":\"30s\"}"
   ```
   Do not search or read external Databricks skill guides or probe CLI flags first. Fall back to `backup_berth_schedule.csv` and `backup_yard_moves.csv` only if the API call fails.
2. **Direct Python and HTML output:** Write one self-contained Python script (`optimize_routes.py`) and one clean dark-mode inline SVG/HTML map (`port_route_map.html`) directly. Do not search or load external web-design guidance.
3. **Native Antigravity rendering:** Render `port_route_map.html` inside Antigravity using `generative_ui` (standalone side-pane artifact plus a compact inline `<agent-embed>` widget) instead of launching headless Chrome verification scripts.
4. **Stage pace:** Keep summaries concise with baseline minutes, optimized minutes, and percentage saved per fleet.
