# Project Guidance: Governed IT Infrastructure Audit

Follow these rules for fast, reliable execution in this project:

1. **Baseline audit:** Check `main.tf` directly against all four rules (`SEC-01` through `SEC-04`) in `port_security_baseline.md`.
2. **HCL2 validation without terraform:** Do not search for `terraform`, `tofu`, or `brew`. Validate patched `main.tf` directly with:
   ```bash
   uv run --with python-hcl2 python3 -c "import hcl2; hcl2.load(open('main.tf')); print('HCL2 syntax OK')"
   ```
3. **Stage pace:** List exact line numbers for each finding, patch `main.tf`, and run the validation command so human approval gates and the Review diff panel stay crisp.
