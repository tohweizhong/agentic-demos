#!/usr/bin/env python3
"""
Utility script to list all configured Engines (Apps) and Data Stores in your GCP Project and Region.
Loads configurations from config.json.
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

def get_access_token():
    """Get OAuth2 access token, checking session_token.json first, then falling back to ADC."""
    import os
    import json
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
    print("🔑 Using Google Application Default Credentials (ADC)")
    return credentials.token

def list_engines(config, token):
    project_id = config.get("GCP_PROJECT_ID")
    location = config.get("GCP_LOCATION", "global")
    endpoint_prefix = f"{location}-" if location != "global" else ""
    
    url = f"https://{endpoint_prefix}discoveryengine.googleapis.com/v1alpha/projects/{project_id}/locations/{location}/collections/default_collection/engines"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "X-Goog-User-Project": project_id
    }
    
    response = requests.get(url, headers=headers)
    if response.status_code == 200:
        engines = response.json().get("engines", [])
        print(f"\n🚀 Configured Search Engines/Apps ({len(engines)} found):")
        print("=" * 60)
        for engine in engines:
            name = engine.get("name").split("/")[-1]
            display_name = engine.get("displayName")
            data_stores = engine.get("dataStoreIds", [])
            print(f"- Engine ID:  {name}")
            print(f"  Name:       {display_name}")
            print(f"  Attached Stores: {', '.join(data_stores)}")
            print("-" * 60)
    else:
        print(f"❌ Failed to list engines: {response.status_code} - {response.text}")

def list_datastores(config, token):
    project_id = config.get("GCP_PROJECT_ID")
    location = config.get("GCP_LOCATION", "global")
    endpoint_prefix = f"{location}-" if location != "global" else ""
    
    url = f"https://{endpoint_prefix}discoveryengine.googleapis.com/v1alpha/projects/{project_id}/locations/{location}/collections/default_collection/dataStores"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "X-Goog-User-Project": project_id
    }
    
    response = requests.get(url, headers=headers)
    if response.status_code == 200:
        data_stores = response.json().get("dataStores", [])
        print(f"\n📂 Configured Data Stores ({len(data_stores)} found):")
        print("=" * 60)
        for store in data_stores:
            name = store.get("name").split("/")[-1]
            display_name = store.get("displayName")
            vertical = store.get("industryVertical")
            config_type = store.get("contentConfig")
            state = store.get("state")
            connector = store.get("connectorName")
            
            print(f"- Store ID:      {name}")
            print(f"  Display Name:  {display_name}")
            print(f"  Vertical:      {vertical}")
            print(f"  Content Type:  {config_type}")
            print(f"  State:         {state}")
            if connector:
                conn_name = connector.split("/")[-1]
                print(f"  Connector:     {conn_name}")
            print("-" * 60)
    else:
        print(f"❌ Failed to list data stores: {response.status_code} - {response.text}")

def main():
    config = load_config()
    print("🔑 Authenticating with Google Cloud...")
    try:
        token = get_access_token()
        print(f"✓ Authenticated. Project: {config.get('GCP_PROJECT_ID')}, Region: {config.get('GCP_LOCATION')}")
        
        list_engines(config, token)
        list_datastores(config, token)
        
    except Exception as e:
        print(f"❌ Authentication failed: {e}")
        print("Please run: gcloud auth application-default login")

if __name__ == "__main__":
    main()
