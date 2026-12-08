# Antigravity Port Operations Demos (Cymbal Port)

Three self-contained 4-minute Google Antigravity demos tailored for maritime and port IT, Operations, and Finance power users.

## Demo Suite

| Folder | Persona | Data Source | Antigravity Features |
| --- | --- | --- | --- |
| [01-port-ops-route](./01-port-ops-route/) | Port Ops and Engineering | Live Databricks SQL warehouse (plus offline CSV backups) | Databricks plugin and CLI, Python route optimization, native `generative_ui` HTML map |
| [02-port-finance-recon](./02-port-finance-recon/) | Finance and Commercial Ops | Local CSV and PDF (`cymbal_port_invoices.csv`, `cymbal_port_tariff_policy.pdf`) | `@` file references, Python audit script, HTML report, `/learn` Skill, Automations |
| [03-port-it-audit](./03-port-it-audit/) | IT, Platform, and Security | Local Terraform repo (`main.tf`, `port_security_baseline.md`) | Multi-project switch, strict Permission Presets, Review diff, human approval gate |

## Quick Start

1. Clone this repository and open each numbered subfolder (`01-port-ops-route`, `02-port-finance-recon`, `03-port-it-audit`) as a Project in Antigravity.
2. For Act 1 live Databricks access, install the Databricks CLI and run `databricks auth login --host <YOUR_DATABRICKS_HOST>`.
3. For Act 3, set strict Permission Presets on `03-port-it-audit` so edits and terminal commands trigger a human approval prompt.
