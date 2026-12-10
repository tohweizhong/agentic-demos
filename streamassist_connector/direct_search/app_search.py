#!/usr/bin/env python3
"""
Flask Web Application for Direct Search API.
Runs on http://localhost:8081.
Requires session_token.json to be populated by app.py (port 8080).
"""

import os
import sys
import json
import requests
from flask import Flask, render_template, request, jsonify

# Ensure parent directory imports work for auto_translate_to_jql
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from run_search import auto_translate_to_jql, parse_natural_query

app = Flask(__name__, template_folder="templates")

# Load configuration from parent directory
def load_config():
    parent_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    config_path = os.path.join(parent_dir, "config.json")
    if not os.path.exists(config_path):
        print(f"❌ Error: Config file not found at {config_path}")
        sys.exit(1)
    with open(config_path, "r") as f:
        return json.load(f)

config = load_config()

def get_session():
    parent_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    session_file = os.path.join(parent_dir, "session_token.json")
    if not os.path.exists(session_file):
        return None
    try:
        with open(session_file, "r") as f:
            return json.load(f)
    except Exception:
        return None

@app.route("/")
def index():
    session_data = get_session()
    if not session_data:
        return """
        <div style="font-family: 'Outfit', sans-serif; padding: 3rem; max-width: 600px; margin: 5rem auto; line-height: 1.6; background: #1a1a2e; color: #fff; border-radius: 12px; box-shadow: 0 8px 32px rgba(0,0,0,0.37); text-align: center;">
            <h2 style="color: #ea4335; font-size: 2rem; margin-bottom: 1rem;">🔑 Login Session Required</h2>
            <p style="color: #b0b0d0; font-size: 1.1rem; margin-bottom: 2rem;">
                No active login session was found. Please authenticate via the main application first.
            </p>
            <a href="http://localhost:8080/login" target="_blank" style="display: inline-block; padding: 0.8rem 2rem; background: #4285f4; color: #fff; text-decoration: none; border-radius: 6px; font-weight: 600; transition: background 0.3s;">
                Login with Google (Port 8080)
            </a>
            <p style="margin-top: 1.5rem; font-size: 0.9rem; color: #707090;">
                Once logged in, refresh this page to access the Direct Search UI.
            </p>
        </div>
        """
        
    return render_template(
        "search.html", 
        user_email=session_data.get("user_email", ""),
        engine_id=config.get("ENGINE_ID")
    )

@app.route("/api/search")
def search_api():
    query = request.args.get("q")
    if not query:
        return jsonify({"error": "Empty query"}), 400
        
    session_data = get_session()
    if not session_data:
        return jsonify({"error": "No login session"}), 401
        
    token = session_data["access_token"]
    user_email = session_data.get("user_email")
    
    project_id = config.get("GCP_PROJECT_ID")
    location = config.get("GCP_LOCATION", "global")
    engine_id = config.get("ENGINE_ID")
    
    endpoint_prefix = f"{location}-" if location != "global" else ""
    url = f"https://{endpoint_prefix}discoveryengine.googleapis.com/v1alpha/projects/{project_id}/locations/{location}/collections/default_collection/engines/{engine_id}/servingConfigs/default_serving_config:search"
    
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "X-Goog-User-Project": project_id
    }
    
    if user_email:
        headers["X-Goog-Authenticated-User-Email"] = f"accounts.google.com:{user_email}"

    # Parse natural language query
    source, term = parse_natural_query(query)

    # Auto-translate query search term to JQL format
    jql_query = auto_translate_to_jql(term)
    
    body = {
        "query": jql_query,
        "pageSize": 20
    }
    
    print(f"📡 API Calling Search: {url} | Query: {jql_query} | Source target: {source}")
    response = requests.post(url, headers=headers, json=body)
    
    if response.status_code != 200:
        return jsonify({"error": response.text}), response.status_code
        
    results = response.json().get("results", [])
    
    formatted_results = []
    for item in results:
        doc = item.get("document", {})
        struct_data = doc.get("structData", {})
        derived_data = doc.get("derivedStructData", {})
        
        # Determine source
        source_type = derived_data.get("source_type") or struct_data.get("source_type")
        entity_type = struct_data.get("entity_type")
        
        # Apply filtering
        is_match = False
        if not source:
            is_match = True
        elif source == "jira":
            if source_type == "jira" or entity_type == "issue":
                is_match = True
        elif source == "confluence":
            if source_type == "confluence" or (source_type and "confluence" in source_type):
                is_match = True
        elif source == "sharepoint":
            if source_type == "sharepoint" or (source_type and "sharepoint" in source_type):
                is_match = True
        elif source == "email":
            if source_type in ["google_mail", "outlook_mail", "gmail", "outlook"]:
                is_match = True
        elif source == "drive":
            if source_type in ["google_drive", "drive"]:
                is_match = True
                
        if not is_match:
            continue
            
        if source_type == "jira" or entity_type == "issue":
            formatted_results.append({
                "type": "jira",
                "key": struct_data.get("key", "N/A"),
                "status": struct_data.get("status", "N/A"),
                "title": struct_data.get("title", "No Title"),
                "project": struct_data.get("project_name", "N/A"),
                "url": struct_data.get("url", "#"),
                "priority": struct_data.get("priority", "Medium"),
                "updated": struct_data.get("updated", "")
            })
        else:
            # Fallback for other data types
            title = derived_data.get("title") or struct_data.get("title") or "Unnamed Document"
            url_link = derived_data.get("url") or struct_data.get("url") or "#"
            formatted_results.append({
                "type": source_type or "unknown",
                "key": "",
                "status": "",
                "title": title,
                "project": "",
                "url": url_link,
                "priority": "",
                "updated": ""
            })
            
    return jsonify({
        "jql_query": jql_query,
        "source": source,
        "results": formatted_results
    })

if __name__ == "__main__":
    print(f"🚀 Launching Direct Search Web App on http://localhost:8081")
    app.run(host="localhost", port=8081, debug=True)
