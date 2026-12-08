# Act 2: Cymbal Port Billing Reconciliation

Offline Finance and Commercial Operations demo for Google Antigravity.

## Files

- `cymbal_port_tariff_policy.pdf`: Synthetic port tariff schedule with 3 billing rules.
- `cymbal_port_invoices.csv`: 12 synthetic vessel invoices containing 3 deliberate overcharges totaling SGD 30,540.00.

## Demo Flow

1. Attach `@cymbal_port_tariff_policy.pdf` and `@cymbal_port_invoices.csv` in Antigravity.
2. Ask the agent to write and execute a Python reconciliation script and generate an HTML exception report.
3. Run `/learn` to save the audit workflow as a reusable `SKILL.md` and open Automations to show scheduled runs.
