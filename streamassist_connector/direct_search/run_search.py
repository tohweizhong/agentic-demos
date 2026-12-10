#!/usr/bin/env python3
"""
Direct Search API Client for Vertex AI Search.
Bypasses conversational agent to query datastores directly.
"""

import os
import sys
import json
import requests
import google.auth
from google.auth.transport.requests import Request

def load_config():
    parent_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    config_path = os.path.join(parent_dir, "config.json")
    if not os.path.exists(config_path):
        print(f"❌ Error: Config file not found at {config_path}")
        sys.exit(1)
    with open(config_path, "r") as f:
        return json.load(f)

def get_access_token():
    parent_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    session_file = os.path.join(parent_dir, "session_token.json")
    if os.path.exists(session_file):
        try:
            with open(session_file, "r") as sf:
                session_data = json.load(sf)
                token = session_data.get("access_token")
                if token:
                    print("🔑 Using active user session from session_token.json")
                    return token, session_data.get("user_email")
        except Exception as e:
            print(f"⚠️ Warning: Failed to load session_token.json: {e}")

    # Fallback to ADC
    credentials, project = google.auth.default(
        scopes=['https://www.googleapis.com/auth/cloud-platform']
    )
    if not credentials.valid:
        credentials.refresh(Request())
    print("🔑 Using Google Application Default Credentials (ADC)")
    
    # Try finding active email in gcloud CLI config if not in session file
    email = None
    try:
        import subprocess
        result = subprocess.run(["gcloud", "config", "get-value", "account"], capture_output=True, text=True)
        if result.returncode == 0:
            email = result.stdout.strip()
    except Exception:
        pass
    
    return credentials.token, email

def parse_natural_query(query: str):
    import re
    # Lowercase and trim query
    q = query.strip().lower()
    
    # 1. Detect target source
    source = None
    if re.search(r'\bjira\b|\bticket\b|\btickets\b|\bissue\b|\bissues\b', q):
        source = "jira"
    elif re.search(r'\bconfluence\b|\bwiki\b|\bpage\b|\bpages\b|\bspace\b|\bspaces\b', q):
        source = "confluence"
    elif re.search(r'\bsharepoint\b', q):
        source = "sharepoint"
    elif re.search(r'\bmail\b|\bmails\b|\bemail\b|\bemails\b|\bgmail\b|\boutlook\b', q):
        source = "email"
    elif re.search(r'\bdrive\b|\bdoc\b|\bdocs\b|\bdocument\b|\bdocuments\b|\bfile\b|\bfiles\b', q):
        source = "drive"
        
    # If no source was explicitly specified, check for JQL operators or keywords
    if not source:
        symbols = ["=", "!=", "~", "!~", "<", ">", "<=", ">="]
        jql_phrases = [
            r'\bis\s+null\b', r'\bis\s+not\s+null\b', r'\bis\s+empty\b', r'\bis\s+not\s+empty\b',
            r'\border\s+by\b', r'\bproject\s+in\b', r'\bstatus\s+in\b', r'\bkey\s+in\b',
            r'\bproject\s*=\s*', r'\bstatus\s*=\s*'
        ]
        if any(sym in q for sym in symbols) or any(re.search(phrase, q) for phrase in jql_phrases):
            source = "jira"
        
    # 2. Extract search term by removing conversational prefixes/suffixes
    # Common prefixes to remove
    prefixes = [
        r"^do you see any (jira|confluence|sharepoint|outlook|gmail|workspace)?\s*(issues|tickets|documents|pages|emails|files|docs|spaces|blogs)?\s*(about|related to|containing|for)\b",
        r"^are there any (jira|confluence|sharepoint|outlook|gmail|workspace)?\s*(issues|tickets|documents|pages|emails|files|docs|spaces|blogs)?\s*(about|related to|containing|for)\b",
        r"^can you find (jira|confluence|sharepoint|outlook|gmail|workspace)?\s*(issues|tickets|documents|pages|emails|files|docs|spaces|blogs)?\s*(about|related to|containing|for)\b",
        r"^do you have any (jira|confluence|sharepoint|outlook|gmail|workspace)?\s*(issues|tickets|documents|pages|emails|files|docs|spaces|blogs)?\s*(about|related to|containing|for)\b",
        r"^is there any (jira|confluence|sharepoint|outlook|gmail|workspace)?\s*(issue|ticket|document|page|email|file|doc|space|blog)?\s*(about|related to|containing|for)\b",
        r"^list (all )?(jira|confluence|sharepoint|outlook|gmail|workspace)?\s*(issues|tickets|documents|pages|emails|files|docs|spaces|blogs)?\s*(about|related to|containing|for)\b",
        r"^show me (all )?(jira|confluence|sharepoint|outlook|gmail|workspace)?\s*(issues|tickets|documents|pages|emails|files|docs|spaces|blogs)?\s*(about|related to|containing|for)\b",
        r"^search for (jira|confluence|sharepoint|outlook|gmail|workspace)?\s*(issues|tickets|documents|pages|emails|files|docs|spaces|blogs)?\s*(about|related to|containing|for)\b",
        r"^find (all )?(jira|confluence|sharepoint|outlook|gmail|workspace)?\s*(issues|tickets|documents|pages|emails|files|docs|spaces|blogs)?\s*(about|related to|containing|for)\b",
        r"^(jira|confluence|sharepoint|outlook|gmail|workspace)?\s*(issues|tickets|documents|pages|emails|files|docs|spaces|blogs)\s*(about|related to|containing|for)\b",
        r"^(about|related to|containing|for)\b"
    ]
    
    term = q
    for pattern in prefixes:
        matched = re.search(pattern, term)
        if matched:
            term = re.sub(pattern, "", term).strip()
            break
            
    # Clean leading source words and trailing punctuation
    term = re.sub(r'^(jira|confluence|sharepoint|outlook|gmail|drive)\s+', '', term).strip()
    term = re.sub(r'[?.\!]+$', '', term).strip()
    
    if not term:
        term = query.strip()
        
    return source, term

def auto_translate_to_jql(query: str) -> str:
    """Detect if the query has JQL keywords/operators. Wrap in text search if not."""
    query_trimmed = query.strip()
    
    # Symbol operators
    symbols = ["=", "!=", "~", "!~", "<", ">", "<=", ">="]
    if any(sym in query_trimmed for sym in symbols):
        return query_trimmed
        
    # Specific JQL phrases
    jql_phrases = [
        r'\bis\s+null\b',
        r'\bis\s+not\s+null\b',
        r'\bis\s+empty\b',
        r'\bis\s+not\s+empty\b',
        r'\border\s+by\b',
        r'\bproject\s+in\b',
        r'\bstatus\s+in\b',
        r'\bkey\s+in\b'
    ]
    
    import re
    if any(re.search(phrase, query_trimmed.lower()) for phrase in jql_phrases):
        return query_trimmed
        
    # Wrap natural language into Jira free-text search syntax
    escaped_query = query_trimmed.replace('"', '\\"')
    return f'text ~ "{escaped_query}"'

def execute_search(query: str, config: dict, verbose: bool = True):
    project_id = config.get("GCP_PROJECT_ID")
    location = config.get("GCP_LOCATION", "global")
    engine_id = config.get("ENGINE_ID")
    
    token, user_email = get_access_token()
    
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
    
    if verbose:
        print("=" * 60)
        print("DIRECT SEARCH API REQUEST")
        print("=" * 60)
        print(f"URL:      {url}")
        print(f"Query:    {query}")
        print(f"Extracted Source: {source}")
        print(f"Extracted Term:   {term}")
        print(f"JQL:      {jql_query}")
        if user_email:
            print(f"User:     {user_email}")
        print("=" * 60)
        print("Sending request...")

    response = requests.post(url, headers=headers, json=body)
    
    if response.status_code != 200:
        print(f"❌ Search failed with status {response.status_code}")
        print(response.text)
        return
        
    results = response.json().get("results", [])
    
    # Filter results by detected source type
    filtered_results = []
    for item in results:
        doc = item.get("document", {})
        struct_data = doc.get("structData", {})
        derived_data = doc.get("derivedStructData", {})
        
        entity_type = struct_data.get("entity_type")
        source_type = derived_data.get("source_type") or struct_data.get("source_type")
        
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
                
        if is_match:
            filtered_results.append(item)
            
    print(f"\n🔍 Found {len(filtered_results)} matches (filtered from {len(results)} raw results):")
    print("=" * 80)
    print(f"{'Key':<10} | {'Status':<10} | {'Title':<35} | {'Project':<15}")
    print("-" * 80)
    
    for item in filtered_results:
        doc = item.get("document", {})
        struct_data = doc.get("structData", {})
        derived_data = doc.get("derivedStructData", {})
        
        entity_type = struct_data.get("entity_type")
        source_type = derived_data.get("source_type") or struct_data.get("source_type")
        
        if source_type == "jira" or entity_type == "issue":
            key = struct_data.get("key", "N/A")
            status = struct_data.get("status", "N/A")
            title = struct_data.get("title", "No Title")
            proj = struct_data.get("project_name", "N/A")
            url_link = struct_data.get("url", "")
            
            # Trim title to fit
            if len(title) > 32:
                title = title[:29] + "..."
                
            print(f"[{source_type.upper()}] {key:<6} | {status:<10} | {title:<30} | {proj}")
            print(f"   ↳ URL: {url_link}")
        else:
            title = derived_data.get("title") or struct_data.get("title") or "Unnamed Document"
            url_link = derived_data.get("url") or struct_data.get("url") or ""
            if len(title) > 32:
                title = title[:29] + "..."
            print(f"[{source_type.upper() if source_type else 'UNKNOWN'}]       |            | {title:<30} |")
            if url_link:
                print(f"   ↳ URL: {url_link}")
        print("-" * 80)

def main():
    config = load_config()
    
    if len(sys.argv) > 1:
        query = " ".join(sys.argv[1:])
    else:
        print("========================================================")
        print("         Direct Search API CLI Client")
        print("========================================================")
        query = input("Enter your search query (JQL or natural text): ")
        if not query.strip():
            print("Empty query. Exiting.")
            sys.exit(0)
            
    execute_search(query, config, verbose=True)

if __name__ == "__main__":
    main()
