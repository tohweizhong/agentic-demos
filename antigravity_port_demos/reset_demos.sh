#!/usr/bin/env bash
set -euo pipefail

DEMO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" DEMO_ROOT="$HOME/Documents/antigravity/psa-agy-demos"DEMO_ROOT="$HOME/Documents/antigravity/psa-agy-demos" pwd)"

if [[ ! -d "$DEMO_ROOT" ]]; then
  echo "Error: $DEMO_ROOT does not exist." >&2
  exit 1
fi

echo "Resetting PSA Antigravity demos under $DEMO_ROOT ..."

# Act 1: 01-port-ops-route
# Remove generated top-level *.py, *.html, *.json, AND any nested 01-port-ops-route/backup_outputs/
# (preserves .env, .env.example, AGENTS.md, README.md, backup_berth_schedule.csv, backup_yard_moves.csv, templates/)
ACT1="$DEMO_ROOT/01-port-ops-route"
if [[ -d "$ACT1" ]]; then
  rm -f "$ACT1"/*.py "$ACT1"/*.html "$ACT1"/*.json
  rm -rf "$ACT1/backup_outputs"
  echo "  [Act 1] Cleaned generated *.py, *.html, *.json, and nested backup_outputs/ in $ACT1 (preserved .env & templates/)"
fi

# Act 2: 02-port-finance-recon
# Remove generated top-level *.py, *.html, *.json, temporary SKILL.md, .agents/,
# global /learn mirror ~/.agents/skills/port-tariff-invoice-audit/,
# AND demo scheduled automation sidecar ~/.gemini/config/sidecars/weekly-port-tariff-audit/
# (preserves AGENTS.md, README.md, cymbal_port_invoices.csv, cymbal_port_tariff_policy.pdf, templates/, and all other sidecars)
ACT2="$DEMO_ROOT/02-port-finance-recon"
if [[ -d "$ACT2" ]]; then
  rm -f "$ACT2"/*.py "$ACT2"/*.html "$ACT2"/*.json "$ACT2"/SKILL.md
  rm -rf "$ACT2/.agents"
  rm -rf "$HOME/.agents/skills/port-tariff-invoice-audit"
  rm -rf "$HOME/.gemini/config/sidecars/weekly-port-tariff-audit"
  find "$ACT2" -maxdepth 4 -type f -name "SKILL.md" -delete
  echo "  [Act 2] Cleaned generated *.py, *.html, *.json, .agents/, ~/.agents/skills/port-tariff-invoice-audit/, and weekly-port-tariff-audit sidecar (preserved templates/)"
fi

# Act 3: 03-port-it-audit
# Hard-reset to demo-baseline tag (wipes both uncommitted edits and any rehearsal commits) + clean untracked files
ACT3="$DEMO_ROOT/03-port-it-audit"
if [[ -d "$ACT3/.git" ]]; then
  git -C "$ACT3" reset --hard demo-baseline
  git -C "$ACT3" clean -fdx
  echo "  [Act 3] Reset $ACT3 hard to demo-baseline and cleaned untracked files"
else
  echo "  [Act 3] Warning: $ACT3 is not a git repository; skipped git reset." >&2
fi

# Act 4: 04-port-app-conductor
# Hard-reset to demo-baseline tag (wipes Conductor commits and conductor/ directory) + clean untracked files
ACT4="$DEMO_ROOT/04-port-app-conductor"
if [[ -d "$ACT4/.git" ]]; then
  git -C "$ACT4" reset --hard demo-baseline
  git -C "$ACT4" clean -fdx
  echo "  [Act 4] Reset $ACT4 hard to demo-baseline and cleaned untracked files"
else
  echo "  [Act 4] Warning: $ACT4 is not a git repository; skipped git reset." >&2
fi

# Note: Root $DEMO_ROOT/backup_outputs/ and $DEMO_ROOT/.gitignore are never touched.
echo "Done! All 4 demo folders (plus Act 2 skill & weekly-port-tariff-audit automation) are reset for the next run."
