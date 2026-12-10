# 🔍 Direct Search API Client vs streamAssist

This directory contains an alternative implementation of the search client using the direct **Discovery Engine servingConfigs:search API**, rather than the conversational `streamAssist` API.

## ❓ Why is it different?

| Feature | `streamAssist` API | Direct Search API |
|---|---|---|
| **Execution Flow** | Conversational Agent (LLM) ➡️ Decides to call self-awareness agent ➡️ Decides to invoke tools. | Direct API call ➡️ Query executed immediately on federated endpoints. |
| **Failure Modes** | If the LLM's system prompt or self-awareness agent states that a connector is unconfigured, it returns a setup template and skips searching. | It queries the datastores regardless of agent system prompts, returning live results. |
| **Query Format** | Natural language queries. | Expects query terms. For Jira/Confluence federated search, the backend forwards the query directly to Jira's JQL parser. |
| **Response Format** | Generative conversational stream of text. | Structured JSON list of documents/tickets (e.g. titles, keys, URLs, status). |

---

## 🏗️ How it works
For federated Jira search, the backend requires valid JQL (Jira Query Language). If a raw natural language query like `"List some issues in my jira"` is sent, Jira rejects it with a `400 Bad Request` JQL syntax error.

To solve this, our direct search script:
1. Detects if a query is a natural language question.
2. Wraps search terms into a JQL-friendly free-text filter: `text ~ "your search term"`.
3. Calls the `servingConfigs/default_serving_config:search` endpoint.
4. Parses and displays issues in a clean terminal table.
