import json
import urllib.request
import urllib.error
import ssl

class ConnectorInfo:
    def __init__(self, connector_id, display_name, status, authorization_url=None):
        self.connector_id = connector_id
        self.display_name = display_name
        self.status = status
        self.authorization_url = authorization_url

class StreamAssistClient:
    def __init__(self, project_id, location, engine_id):
        self.project_id = project_id
        self.location = location
        self.engine_id = engine_id
        self.base_url = f"https://discoveryengine.googleapis.com/v1alpha/projects/{project_id}/locations/{location}/collections/default_collection/engines/{engine_id}"
        # Disable SSL verification for development/testing environments (common on macOS)
        self.ssl_context = ssl._create_unverified_context()

    def get_connector(self, connector_id, credentials):
        url = f"{self.base_url}/connectors/{connector_id}"
        req = urllib.request.Request(url)
        req.add_header("Authorization", f"Bearer {credentials}")
        req.add_header("Content-Type", "application/json")
        req.add_header("X-Goog-User-Project", self.project_id)

        try:
            with urllib.request.urlopen(req, context=self.ssl_context) as response:
                data = json.loads(response.read().decode("utf-8"))
                
                # Check status and parse authorization URL
                kms_status = data.get("kmsTokenStatus", {})
                status = kms_status.get("status", "NOT_CONNECTED")
                auth_url = kms_status.get("authorizationUrl", None)
                
                return ConnectorInfo(
                    connector_id=connector_id,
                    display_name=data.get("displayName", connector_id.capitalize()),
                    status=status,
                    authorization_url=auth_url
                )
        except urllib.error.HTTPError as e:
            # If the connector resource exists but has not been set up, handle specific details or raise
            raise Exception(f"Failed to fetch connector: {e.code} - {e.read().decode('utf-8')}")
        except Exception as e:
            raise Exception(f"Failed to fetch connector: {str(e)}")

    def publish_oauth_tokens(self, connector_id, auth_code, state, credentials):
        url = f"{self.base_url}/connectors/{connector_id}:publishOAuthTokens"
        payload = {
            "authorizationCode": auth_code,
            "state": state
        }
        
        req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), method="POST")
        req.add_header("Authorization", f"Bearer {credentials}")
        req.add_header("Content-Type", "application/json")
        req.add_header("X-Goog-User-Project", self.project_id)

        try:
            with urllib.request.urlopen(req, context=self.ssl_context) as response:
                return response.read().decode("utf-8")
        except urllib.error.HTTPError as e:
            raise Exception(f"Failed to publish OAuth tokens: {e.code} - {e.read().decode('utf-8')}")
        except Exception as e:
            raise Exception(f"Failed to publish OAuth tokens: {str(e)}")

    def query(self, query_text, credentials):
        """
        Query the Gemini Enterprise search engine to retrieve answers (including federated Jira search results)
        """
        url = f"{self.base_url}/servingConfigs/default_search:search"
        payload = {
            "query": query_text,
            "pageSize": 5
        }

        req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), method="POST")
        req.add_header("Authorization", f"Bearer {credentials}")
        req.add_header("Content-Type", "application/json")
        req.add_header("X-Goog-User-Project", self.project_id)

        try:
            with urllib.request.urlopen(req, context=self.ssl_context) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            raise Exception(f"Search query failed: {e.code} - {e.read().decode('utf-8')}")
        except Exception as e:
            raise Exception(f"Search query failed: {str(e)}")
