#!/usr/bin/env python3
"""
Invoke a Gemini Enterprise search app using the v1alpha streamAssist REST API.
Loads all GCP/Enterprise configuration from config.json.
"""

import os
import sys
import json
import requests
import google.auth
from google.auth.transport.requests import Request

def load_config():
    config_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")
    if not os.path.exists(config_path):
        print(f"❌ Error: Config file not found at {config_path}")
        print("Please copy config.json.example to config.json and fill in your details.")
        sys.exit(1)
        
    with open(config_path, "r") as f:
        return json.load(f)

def get_access_token(use_id_token=False):
    """Get OAuth2 access token or ID token, checking session_token.json first, then falling back to ADC."""
    session_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "session_token.json")
    if os.path.exists(session_file):
        try:
            with open(session_file, "r") as sf:
                session_data = json.load(sf)
                token = session_data.get("access_token")
                if token:
                    print("🔑 Using active user session from session_token.json")
                    return token
        except Exception as e:
            print(f"⚠️ Warning: Failed to load session_token.json: {e}")

    credentials, project = google.auth.default(
        scopes=['https://www.googleapis.com/auth/cloud-platform']
    )
    if not credentials.valid:
        credentials.refresh(Request())
    if use_id_token and hasattr(credentials, 'id_token') and credentials.id_token:
        return credentials.id_token
    print("🔑 Using Google Application Default Credentials (ADC)")
    return credentials.token

def invoke_streamassist(query: str, config: dict, verbose: bool = True) -> str:
    """Invoke a Gemini Enterprise search app using the v1alpha streamAssist REST API."""
    project_id = config.get("GCP_PROJECT_ID")
    location = config.get("GCP_LOCATION", "global")
    collection = "default_collection"
    engine_id = config.get("ENGINE_ID")
    assistant_id = config.get("ASSISTANT_ID", "default_assistant")

    if not project_id or not engine_id:
        print("❌ Error: GCP_PROJECT_ID and ENGINE_ID must be specified in config.json")
        sys.exit(1)

    # Construct the full resource name for the assistant
    assistant_name = f"projects/{project_id}/locations/{location}/collections/{collection}/engines/{engine_id}/assistants/{assistant_id}"
    endpoint_prefix = f"{location}-" if location != "global" else ""
    url = f"https://{endpoint_prefix}discoveryengine.googleapis.com/v1alpha/{assistant_name}:streamAssist"

    if verbose:
        print("=" * 60)
        print("GEMINI ENTERPRISE - STREAM ASSIST INVOCATION")
        print("=" * 60)
        print(f"Project: {project_id}")
        print(f"Location: {location}")
        print(f"Engine ID: {engine_id}")
        print(f"Query: {query}")
        print("=" * 60)

    token = get_access_token(use_id_token=False)

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "X-Goog-User-Project": project_id
    }

    # Try reading user email from session_token.json first, fallback to config
    session_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "session_token.json")
    user_email = None
    if os.path.exists(session_file):
        try:
            with open(session_file, "r") as sf:
                session_data = json.load(sf)
                user_email = session_data.get("user_email")
        except Exception:
            pass
    if not user_email:
        user_email = config.get("USER_EMAIL")

    if user_email:
        headers["X-Goog-Authenticated-User-Email"] = f"accounts.google.com:{user_email}"

    body = {
        "query": {
            "text": query
        }
    }

    if verbose:
        print("\nRequest URL:", url)
        print("Request body:")
        print(json.dumps(body, indent=2))
        print("\nConnecting...")

    response = requests.post(url, headers=headers, json=body, stream=True)

    if verbose:
        print(f"Response status: {response.status_code}\n")

    if response.status_code != 200:
        error_msg = f"Error {response.status_code}: {response.text}"
        print("ERROR:")
        print("-" * 60)
        print(error_msg)
        print("-" * 60)
        if response.status_code in [401, 403] and os.path.exists(session_file):
            print("\n💡 Tip: Your session token in session_token.json may have expired or is unauthorized.")
            print("Please open http://localhost:8080 in your browser to re-authenticate and refresh the token.\n")
        return ""

    if verbose:
        print("Response:")
        print("-" * 60)

    full_response = []
    response_text = response.text

    def process_data_object(data):
        if not isinstance(data, dict):
            return
        
        # Case A: planStep chunks
        if "planStep" in data and "parts" in data["planStep"]:
            for part in data["planStep"]["parts"]:
                if isinstance(part, dict) and "text" in part:
                    text = part["text"]
                    if verbose:
                        print(text, end="", flush=True)
                    full_response.append(text)

        # Case B: answer chunks
        elif "answer" in data and "replies" in data["answer"]:
            for reply in data["answer"]["replies"]:
                if "groundedContent" in reply and "content" in reply["groundedContent"]:
                    content_obj = reply["groundedContent"]["content"]
                    if "text" in content_obj:
                        text = content_obj["text"]
                        # Only output actual text (exclude reasoning steps / thought process)
                        if not content_obj.get("thought", False):
                            if verbose:
                                print(text, end="", flush=True)
                            full_response.append(text)

    try:
        trimmed_text = response_text.strip()
        # Try decoding as a single JSON array
        if trimmed_text.startswith('[') and trimmed_text.endswith(']'):
            data_array = json.loads(trimmed_text)
            for item in data_array:
                process_data_object(item)
        else:
            # Try decoding line by line
            for line in response_text.split('\n'):
                line = line.strip().rstrip(',')
                if line.startswith('['):
                    line = line[1:]
                if line.endswith(']'):
                    line = line[:-1]
                line = line.strip().rstrip(',')
                if not line:
                    continue
                try:
                    data = json.loads(line)
                    process_data_object(data)
                except json.JSONDecodeError:
                    continue
    except json.JSONDecodeError:
        # Fallback: if JSON parsing fails completely, print and return the raw text
        if verbose:
            print(response_text)
        return response_text

    if verbose:
        print("\n" + "-" * 60)

    return "".join(full_response)

def main():
    config = load_config()
    
    if len(sys.argv) > 1:
        query = " ".join(sys.argv[1:])
    else:
        # Ask for a query if none provided
        print("========================================================")
        print("    StreamAssist Gemini Enterprise CLI Client")
        print("========================================================")
        query = input("Enter your query for Gemini Enterprise: ")
        if not query.strip():
            print("Empty query. Exiting.")
            sys.exit(0)

    invoke_streamassist(query, config, verbose=True)

if __name__ == "__main__":
    main()
