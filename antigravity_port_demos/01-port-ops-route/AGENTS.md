# Project Guidance: Port Operations Route Optimization

Follow these rules for fast, deterministic execution in this project:

1. **Databricks SQL shortcut (Turn 1):** Read `DATABRICKS_HOST`, `DATABRICKS_WAREHOUSE_ID`, and `DATABRICKS_SCHEMA` from `.env`. Query live tables with one `databricks` CLI call (pass `DATABRICKS_HOST` as an env var, not `--host`):
   ```bash
   DATABRICKS_HOST="$DATABRICKS_HOST" databricks api post /api/2.0/sql/statements --json "{\"warehouse_id\":\"$DATABRICKS_WAREHOUSE_ID\",\"statement\":\"SELECT * FROM ${DATABRICKS_SCHEMA}.berth_schedule\",\"wait_timeout\":\"30s\"}"
   ```
   Do not read external Databricks skill guides or probe CLI flags first.
2. **Deterministic optimizer and HTML map (Turn 2):** Run `python3 templates/render_map.py` directly. It queries live Databricks SQL (with automatic CSV fallback), computes priority-first minimum-deadhead routes, and renders `port_route_map.html` from `templates/route_map.html` (preserving the animated AGV moving dots). Do not write new HTML or CSS from scratch.
3. **Live berth closure re-plan (Turn 3):** When asked to close a berth (for example `T02` for `2` hours), run:
   ```bash
   python3 templates/render_map.py --close-berth T02 --delay-hours 2
   ```
   Then re-render `port_route_map.html`.
4. **Native Antigravity rendering:** Display `port_route_map.html` inside Antigravity using `generative_ui` (standalone side-pane artifact plus a compact inline `<agent-embed>` widget) instead of headless Chrome.
5. **Stage pace:** Keep chat summaries concise with baseline minutes, optimized minutes, percentage saved, and per-fleet breakdown.
