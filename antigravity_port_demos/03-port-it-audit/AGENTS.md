# Project Guidance: Governed IT Infrastructure Audit

Follow these rules for fast, governed two-turn execution in this project:

1. **Read-only audit first (Turn 1):** When asked to audit `main.tf`, check all four rules (`SEC-01` through `SEC-04`) in `port_security_baseline.md`, list each finding with exact line numbers, and STOP. Never edit `main.tf` or run terminal commands during an audit-only request.
2. **Patch and validate only when asked (Turn 2):** Only when the user asks to patch or remediate, edit `main.tf` for all four rules and validate syntax without `terraform`, `tofu`, or `brew` using:
   ```bash
   uv run --with python-hcl2 python3 -c "import hcl2; hcl2.load(open('main.tf')); print('HCL2 syntax OK')"
   ```
3. **Stage pace:** Keep each turn short and focused so the human approval gate and the Review diff panel stay crisp.
