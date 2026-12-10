# Vertex AI Agent Gateway Demo

This repository contains a Python agent built using the Google **Agent Development Kit (ADK)** and deployed to Vertex AI **Agent Engine (Reasoning Engine)**.

The agent is configured to use the **Gemini 2.5 Flash** model and includes the **Google Search tool** for grounding responses with live search results.

---

## What Was Accomplished

1.  **Added Google Search Grounding:** 
    *   Integrated the built-in `google_search` tool from `google.adk.tools.google_search_tool` to enable web search capabilities for the agent.
2.  **Configured Environment Variables (`set_vars.sh`):** 
    *   Created a script to set the target Google Cloud project (`weizhong-project03`) and configured quota/billing variables to avoid GCP authentication & billing mismatches.
3.  **Optimized Model Selection:** 
    *   Migrated the agent model to the highly efficient, native Vertex AI-supported `gemini-2.5-flash` model.
4.  **Deployment Automation (`deploy_to_ae.sh`):** 
    *   Wrote a script that automatically sources environment configurations, validates required variables, resolves the correct virtual environment ADK path, and deploys the agent to Vertex AI.
5.  **Successful Cloud Deployment:** 
    *   Deployed the agent to Google Cloud Reasoning Engine.

---

## Repository Structure

*   **[my_agent/](file:///Users/weizhongt/coding/agentic-demos/agent_gateway_test/my_agent/)** - Python package containing the agent definition.
    *   **[agent.py](file:///Users/weizhongt/coding/agentic-demos/agent_gateway_test/my_agent/agent.py)** - Configures the `Agent` instance with its instruction, Gemini model, and the Google Search tool.
    *   **[.env](file:///Users/weizhongt/coding/agentic-demos/agent_gateway_test/my_agent/.env)** - Environment variables for the agent package.
*   **[set_vars.sh](file:///Users/weizhongt/coding/agentic-demos/agent_gateway_test/set_vars.sh)** - Shell script for local development environment setup.
*   **[deploy_to_ae.sh](file:///Users/weizhongt/coding/agentic-demos/agent_gateway_test/deploy_to_ae.sh)** - Deployment script for Vertex AI Agent Engine.
*   **[wz.venv/](file:///Users/weizhongt/coding/agentic-demos/agent_gateway_test/wz.venv/)** - Python virtual environment containing library dependencies.

---

## Local Development and Testing

### 1. Start the Local Web UI
You can test the agent locally in a browser playground. Run the following command from the workspace root:

```bash
adk web
```
Once started, access the local interface at: [http://127.0.0.1:8000](http://127.0.0.1:8000)

---

## Cloud Deployment Flow

To deploy updates or rebuild the agent in Vertex AI:

### Step 1: Configure Project IDs
If your project ID changes, update it inside [set_vars.sh](file:///Users/weizhongt/coding/agentic-demos/agent_gateway_test/set_vars.sh).

### Step 2: Source the Environment
Load variables into your active shell:
```bash
source set_vars.sh
```

### Step 3: Run Deployment Script
Deploy your agent package using:
```bash
bash deploy_to_ae.sh
```

---

## Active Deployment Information

*   **Agent Engine Resource:** `projects/699113512731/locations/us-central1/reasoningEngines/1947785398360997888`
*   **Google Cloud Console Playground:** [Vertex AI Agent Playground](https://console.cloud.google.com/vertex-ai/agents/agent-engines/locations/us-central1/agent-engines/1947785398360997888/playground?project=699113512731)
