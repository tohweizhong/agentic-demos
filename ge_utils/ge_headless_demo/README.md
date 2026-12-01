# Headless Gemini Enterprise App Demo

Zero-dependency Python and HTML demo showing a custom frontend calling a Gemini Enterprise app headlessly over REST (`streamAssist` v1 and agent discovery `v1alpha`). `ge_client.py` also includes an optional `add_context_file` helper (`v1alpha` `sessions:addContextFile`) that is not wired into the web UI and has not been live-tested.

## Quick Start

1. Authenticate with a licensed Google Cloud user:

   ```bash
   gcloud auth login
   ```

2. Run the unit tests:

   ```bash
   python3 -m unittest discover -s . -p "test_*.py" -v
   ```

3. Run a live multi-turn CLI test in Singapore (`sg`):

   ```bash
   python3 cli_demo.py \
     --project YOUR_PROJECT_ID \
     --location sg \
     --engine YOUR_ENGINE_ID \
     --list-agents \
     --query "Reply with exactly: SG_HEADLESS_OK" \
     --follow-up "Repeat the exact marker from my previous turn."
   ```

4. Start the local demo web UI:

   ```bash
   python3 server.py --port 8090 --project YOUR_PROJECT_ID --location sg --engine YOUR_ENGINE_ID
   ```

   Open `http://127.0.0.1:8090` in Chrome.

## Important Product Limits (Verified 28 Nov 2026)

- **`streamAssist` `agentsSpec` supports Core Assistant, Deep Research, and Workflow Builder (low-code) agents and workflows.** Custom ADK/A2A agents registered in GE cannot run directly via headless `streamAssist`. Call custom ADK/A2A agents directly over their Agent Runtime or A2A endpoint behind Agent Gateway.
- **Auth:** Use End-User Credentials (WIF or OAuth) when calling connectors with per-user ACLs. Service Account tokens work for shared RAG only.
