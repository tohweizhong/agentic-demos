# Act 4 Fast-Path Rules (Conductor Spec-Driven Development)
- Follow the Conductor workflow in order: `conductor-setup` -> `conductor-new-track` -> `conductor-implement`.
- Default `conductor-setup` to **Autogenerate Mode**: skip multi-step interviews and directly draft `product.md`, `product-guidelines.md`, `tech-stack.md`, and `workflow.md` for quick approval.
- Default the technical stack to **Python 3 standard library (`http.server` / `json`), `unittest`, and one self-contained HTML page** served on `localhost` (offline, zero `npm` or `brew` installs).
- Keep `conductor/` specs, plans, and stage responses concise and scannable for a live demo audience.
- Verify the app with `python3 -m py_compile`, `python3 -m unittest`, and a quick local `curl` / browser check before declaring completion.
- Keep all edits strictly inside this repository so the Antigravity Review diff highlights every change cleanly.
