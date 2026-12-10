# Design Doc: Jira Federated Connector Authorization with StreamAssist API

This design document provides the architecture, endpoints, and step-by-step instructions for implementing Jira federated connector authorization inside a custom Customer UI and Backend.

It is designed to be consumed by an agent or developer to build a secure integration using the **StreamAssist client library**, where Gemini Enterprise manages the tokens and the frontend is hosted by the customer.

---

## 1. Architecture Overview

The architecture involves five main components:
1.  **Users**: The enterprise end-users interacting with the Customer UI.
2.  **Customer UI (Web Frontend)**: The custom-built user interface hosted by the customer (e.g., `www.cust.com`).
3.  **Customer Backend (BE)**: The customer-hosted server mediating communication and securing API calls.
4.  **Google OAuth Redirect Handler**: A Google-hosted page (`auth.cloudactions.google.com`) that receives the OAuth redirect and posts the Jira auth code back to the parent window.
5.  **StreamAssist API / Gemini Enterprise**: Google's backend API that generates authorization URLs and stores/manages Jira OAuth tokens.

### Sequence Diagram

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant UI as Customer UI
    participant BE as Customer BE
    participant SA as StreamAssist Client SDK
    participant GE as Gemini Enterprise API
    participant Jira as Jira Auth Server (Atlassian)
    participant RH as Google Redirect Handler

    Note over User, BE: Phase A: User Authenticated with Customer & Google
    
    Note over User, GE: Phase B: Fetching Jira Connector Status
    UI->>BE: Query Jira connector status
    BE->>SA: get_connector("jira")
    SA->>GE: GET /v1alpha/.../engines/{engine}/connectors/jira
    GE-->>SA: Return connector details & Jira Auth URL
    SA-->>BE: Return connector details & Jira Auth URL
    BE-->>UI: Send Jira connector status & Auth URL
    
    Note over User, GE: Phase C: Jira Connector Authorization Flow
    UI->>User: Display Jira "Authorize" button
    User->>UI: Click "Authorize"
    UI->>Jira: Open Atlassian OAuth Consent Page in Popup / New Window
    User->>Jira: Authenticate & Grant Consent
    Jira->>RH: Redirect to auth.cloudactions.google.com/redirect/success?code=XYZ&state=ABC
    Note over RH: Google Redirect Handler processes Jira OAuth callback
    RH-->>UI: window.opener.postMessage({code: "XYZ", state: "ABC"})
    Note over UI: Close Popup Window
    UI->>BE: POST /api/connectors/authorize {code: "XYZ", state: "ABC", connectorId: "jira"}
    BE->>SA: publish_oauth_tokens(connector_id="jira", auth_code="XYZ", state="ABC")
    SA->>GE: POST /v1alpha/.../engines/{engine}/connectors/jira:publishOAuthTokens
    GE-->>SA: 200 OK
    SA-->>BE: Success
    BE-->>UI: Jira Connector Status: Connected
    UI->>User: Show Active Chat with Jira Federated Search
```

---

## 2. Configuration (`config.json`)

The application consumes configuration from a `config.json` file to parameterize Google Cloud Project information, engine details, and Jira credentials.

Refer to [config.json](file:///Users/weizhongt/coding/agentic-demos/streamassist_fed_connector/config.json) for the format:
*   `gcp`: Holds `project_id`, `project_number`, `location`, and `engine_id`.
*   `oauth`: Google OAuth credentials for logging into the Gemini Enterprise console/APIs.
*   `connectors.jira`: Client ID, Client Secret, Atlassian Instance URL, and Redirect URI for Jira.

---

## 3. StreamAssist API Integration

The Customer Backend uses the `StreamAssist` SDK (or wrapper library) to communicate with Gemini Enterprise. The client is initialized using configurations parsed from `config.json`.

### 3.1. Fetch Jira Connector Status
*   **Request**: `GET /api/connectors/jira` (Customer UI to Customer BE)
*   **SDK Action**: Calls the `get_connector` method:
    ```python
    connector_info = client.get_connector("jira")
    ```
*   **Expected response object fields**:
    *   `connector_id`: `"jira"`
    *   `display_name`: `"Jira Cloud"`
    *   `status`: `"NOT_CONNECTED"` or `"CONNECTED"`
    *   `authorization_url`: `"https://auth.atlassian.com/authorize?..."` (provided if `status` is `"NOT_CONNECTED"`)

### 3.2. Complete Jira Connector Authorization
*   **Request**: `POST /api/connectors/authorize` (Customer UI to Customer BE)
    ```json
    {
      "connectorId": "jira",
      "code": "JIRA_AUTH_CODE",
      "state": "STATE_VALUE"
    }
    ```
*   **SDK Action**: Calls `publish_oauth_tokens`:
    ```python
    client.publish_oauth_tokens(
        connector_id="jira",
        auth_code="JIRA_AUTH_CODE",
        state="STATE_VALUE"
    )
    ```

---

## 4. Code Implementation Blueprints

### 4.1. Backend Blueprint (Python + FastAPI + StreamAssist)

```python
import json
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel
from streamassist import StreamAssistClient  # StreamAssist SDK import

app = FastAPI()

# Load configuration
with open("config.json", "r") as f:
    config = json.load(f)

# Initialize StreamAssistClient
client = StreamAssistClient(
    project_id=config["gcp"]["project_id"],
    location=config["gcp"]["location"],
    engine_id=config["gcp"]["engine_id"]
)

class AuthorizeRequest(BaseModel):
    connectorId: str
    code: str
    state: str

@app.get("/api/connectors/jira")
def get_jira_connector(authorization: str = Header(None)):
    if not authorization:
        raise HTTPException(status_code=401, detail="Missing Authorization Header")

    # Set authentication header for the client SDK if needed, e.g. client.set_credentials(authorization)
    # Extract token from header and invoke SDK
    user_token = authorization.replace("Bearer ", "")
    
    try:
        connector_info = client.get_connector("jira", credentials=user_token)
        return {
            "connectorId": connector_info.connector_id,
            "displayName": connector_info.display_name,
            "status": connector_info.status,
            "authorizationUrl": connector_info.authorization_url
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"StreamAssist client failed: {str(e)}")

@app.post("/api/connectors/authorize")
def authorize_connector(req: AuthorizeRequest, authorization: str = Header(None)):
    if not authorization:
        raise HTTPException(status_code=401, detail="Missing Authorization Header")
    if req.connectorId != "jira":
        raise HTTPException(status_code=400, detail="Only 'jira' connector is supported")

    user_token = authorization.replace("Bearer ", "")

    try:
        # Publish OAuth tokens using StreamAssist API
        client.publish_oauth_tokens(
            connector_id="jira",
            auth_code=req.code,
            state=req.state,
            credentials=user_token
        )
        return {"status": "CONNECTED"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to publish token via StreamAssist: {str(e)}")
```

### 4.2. Frontend Blueprint (JavaScript)

```javascript
// Function to launch the Jira OAuth consent page in a popup window
function authorizeJira(authorizationUrl) {
  const width = 600;
  const height = 700;
  const left = window.screen.width / 2 - width / 2;
  const top = window.screen.height / 2 - height / 2;
  
  // Open popup
  const popup = window.open(
    authorizationUrl,
    "Authorize Jira",
    `width=${width},height=${height},top=${top},left=${left},resizable=yes,scrollbars=yes`
  );

  // Define message listener to receive credentials from Google's redirect handler
  const messageListener = async (event) => {
    // Safety check: verify origin
    if (event.origin !== "https://auth.cloudactions.google.com") {
      return;
    }

    const { code, state } = event.data;
    if (code && state) {
      // Clean up listener and close popup
      window.removeEventListener("message", messageListener);
      if (popup) popup.close();

      // Submit credentials to the Customer Backend
      try {
        const response = await fetch("/api/connectors/authorize", {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "Authorization": `Bearer ${getUserGoogleToken()}`
          },
          body: JSON.stringify({ connectorId: "jira", code, state })
        });
        const result = await response.json();
        if (result.status === "CONNECTED") {
          alert("Jira Connector successfully authorized and connected!");
          refreshJiraStatus();
        }
      } catch (error) {
        console.error("Error authorizing Jira connector:", error);
      }
    }
  };

  // Register listener
  window.addEventListener("message", messageListener);
}
```

---

## 5. Coding Agent Implementation Tasks

Follow these steps to generate the application:
1.  **Read Configuration**: Implement parser for `config.json`.
2.  **Mock or Fetch User OAuth**: Create login flow simulating standard Google 3LO to obtain `user_goog_oauth_token`.
3.  **Build API Server**: Implement FastAPI endpoints for retrieving Jira status (`/api/connectors/jira`) and authorization (`/api/connectors/authorize`) using the `streamassist` SDK stubs.
4.  **Create Custom Dashboard**: Implement HTML page displaying Jira connection status with dynamic styling. Wire up the `window.open` popup logic for the Atlassian callback.
5.  **Integration Testing**: Verify flow by triggering OAuth popup, simulating callback, and inspecting `publish_oauth_tokens` requests for Jira.
