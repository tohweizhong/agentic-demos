# Project Guidance: Port Billing Reconciliation

Follow these rules for fast, deterministic execution in this project:

1. **Deterministic tariff audit and HTML report:** When asked to audit invoices against the tariff policy and show or render the billing exception report, run `python3 templates/render_exception_report.py` directly (do not require the user to mention Python or the HTML file name). It parses `cymbal_port_tariff_policy.pdf`, audits `cymbal_port_invoices.csv` with exact `Decimal` math across Rules 1 to 3, and renders `port_billing_exception_report.html` from `templates/exception_report.html`. Do not write new HTML or CSS from scratch.
2. **Native Antigravity rendering:** Display `port_billing_exception_report.html` directly inside Antigravity using `generative_ui` (side-pane artifact) instead of headless Chrome.
3. **Stage pace:** Print a compact table of the flagged invoices, violated rules, and total recoverable SGD variance.
4. **Skill save default (`/learn`):** When asked to save this tariff audit procedure as a reusable skill, name it `port-tariff-invoice-audit` and write it to `.agents/skills/port-tariff-invoice-audit/SKILL.md`.
