#!/usr/bin/env python3
import os
import sys
import json
import requests

# Add absolute workspace folders to sys.path
sys.path.append("/Users/weizhongt/coding/agentic-demos/streamassist_connector")
sys.path.append("/Users/weizhongt/coding/agentic-demos/streamassist_connector/direct_search")

from run_search import load_config, get_access_token

def test_search_with_filter(query: str, filter_str: str, target_type: str = "engine", target_id: str = None):
    config = load_config()
    project_id = config.get("GCP_PROJECT_ID")
    location = config.get("GCP_LOCATION", "global")
    
    if not target_id:
        target_id = config.get("ENGINE_ID") if target_type == "engine" else "jira-mar26-3_1772607027254_issue"
        
    token, user_email = get_access_token()
    
    endpoint_prefix = f"{location}-" if location != "global" else ""
    if target_type == "engine":
        url = f"https://{endpoint_prefix}discoveryengine.googleapis.com/v1alpha/projects/{project_id}/locations/{location}/collections/default_collection/engines/{target_id}/servingConfigs/default_serving_config:search"
    else:
        url = f"https://{endpoint_prefix}discoveryengine.googleapis.com/v1alpha/projects/{project_id}/locations/{location}/collections/default_collection/dataStores/{target_id}/servingConfigs/default_serving_config:search"
        
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "X-Goog-User-Project": project_id
    }
    if user_email:
        headers["X-Goog-Authenticated-User-Email"] = f"accounts.google.com:{user_email}"
        
    body = {
        "query": query,
        "pageSize": 10
    }
    if filter_str:
        body["filter"] = filter_str
        
    print(f"📡 Request URL: {url}")
    print(f"📡 Request Body: {json.dumps(body)}")
    response = requests.post(url, headers=headers, json=body)
    print(f"Status Code: {response.status_code}")
    if response.status_code != 200:
        print(response.text)
        return
        
    results = response.json().get("results", [])
    print(f"Found {len(results)} results:")
    for item in results:
        doc = item.get("document", {})
        struct_data = doc.get("structData", {})
        derived_data = doc.get("derivedStructData", {})
        
        source_type = derived_data.get("source_type") or struct_data.get("source_type")
        title = derived_data.get("title") or struct_data.get("title") or "Unnamed"
        print(f"- [{source_type}] {title}")

if __name__ == "__main__":
    filter_expr = sys.argv[1] if len(sys.argv) > 1 else ""
    query_str = sys.argv[2] if len(sys.argv) > 2 else "identity"
    target_type = sys.argv[3] if len(sys.argv) > 3 else "engine"
    target_id = sys.argv[4] if len(sys.argv) > 4 else None
    
    print(f"Testing search for '{query_str}' using target_type '{target_type}' ({target_id or 'default'}) with filter: {filter_expr}")
    test_search_with_filter(query_str, filter_expr, target_type, target_id)
