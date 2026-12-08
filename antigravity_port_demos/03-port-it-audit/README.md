# Act 3: Cymbal Port Governed IT Infrastructure Audit

Offline IT, Platform, and Security demo for Google Antigravity.

## Files

- `port_security_baseline.md`: Four mandatory cloud security rules (`SEC-01` through `SEC-04`).
- `main.tf`: Synthetic GCP Terraform configuration with four intentional security violations.

## Demo Flow

1. Open this folder as a separate Project in Antigravity.
2. Set strict **Permission Presets** on this Project (require human approval before file edits and terminal commands).
3. Attach `@main.tf` and `@port_security_baseline.md` and ask the agent to audit violations, patch `main.tf`, and run a validation check.
4. Show the live approval gate and inspect the diff in the Review panel before approving.
