# Act 4: Cymbal Port Vessel Arrival & Berth Status Web App (Conductor SDD)

Lightweight Spec-Driven Development (SDD) demo for Google Antigravity using the **Conductor** plugin.

## Goal
Use Conductor's structured workflow (`conductor-setup` → `conductor-new-track` → `conductor-implement`) to specify, plan, and build a self-contained **Cymbal Port Vessel Arrival & Berth Status Web App**:
- Zero external cloud credentials or package installs required
- Python 3 standard library HTTP server (`http.server`) + single-file dark-mode HTML/CSS/JS frontend (or FastAPI if `.venv` is present)
- Live vessel arrival board, berth occupancy cards, filter/search controls, and status toggles

## Stage Flow
1. Initialize project context with Conductor (`conductor-setup`).
2. Create a feature track & spec (`conductor-new-track`).
3. Implement and verify the app cleanly (`conductor-implement`), inspecting the git diff in the Review panel.
