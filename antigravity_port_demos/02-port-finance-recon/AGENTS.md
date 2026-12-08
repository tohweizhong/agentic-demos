# Project Guidance: Port Billing Reconciliation

Follow these rules for fast, reliable execution in this project:

1. **Direct audit:** Read `cymbal_port_invoices.csv` and `cymbal_port_tariff_policy.pdf` directly using Python standard libraries (`csv`, `re`, or built-in PDF reading).
2. **Single-pass script and HTML:** Write one self-contained Python script (`audit_invoices.py`) that verifies every invoice against all three tariff rules and generates a clean standalone HTML exception report (`finance_exceptions.html`). Do not search or load external web-design guidance.
3. **Native Antigravity rendering:** Render `finance_exceptions.html` directly inside Antigravity using `generative_ui` (side-pane artifact) instead of running headless Chrome verification scripts.
4. **Stage pace:** Print a compact table of flagged invoices and total recoverable SGD variance.
