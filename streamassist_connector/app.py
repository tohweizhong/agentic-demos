#!/usr/bin/env python3
"""
Flask Web Application Wrapper for Gemini Enterprise streamAssist.
Supports Google 3-Legged OAuth (3LO) to propagate end-user identities.
"""

import os
import sys
import json
import secrets
import requests
from flask import Flask, session, request, redirect, jsonify, Response, render_template

# Load configurations
def load_config():
    config_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")
    if not os.path.exists(config_path):
        print(f"❌ Error: Config file not found at {config_path}")
        sys.exit(1)
    with open(config_path, "r") as f:
        return json.load(f)

config = load_config()

class StreamJsonParser:
    def __init__(self):
        self.buffer = ""
        self.decoder = json.JSONDecoder()
        
    def feed(self, text):
        self.buffer += text
        objects = []
        
        while True:
            self.buffer = self.buffer.strip()
            if not self.buffer:
                break
                
            if self.buffer.startswith('['):
                self.buffer = self.buffer[1:].strip()
                continue
                
            if self.buffer.startswith(','):
                self.buffer = self.buffer[1:].strip()
                continue
                
            if self.buffer.startswith(']'):
                self.buffer = self.buffer[1:].strip()
                continue
                
            try:
                obj, index = self.decoder.raw_decode(self.buffer)
                objects.append(obj)
                self.buffer = self.buffer[index:].strip()
            except json.JSONDecodeError:
                break
                
        return objects

app = Flask(__name__)
# Secure secret key for sessions
app.secret_key = config.get("SESSION_SECRET_KEY", secrets.token_hex(24))

GOOGLE_CLIENT_ID = config.get("GOOGLE_CLIENT_ID")
GOOGLE_CLIENT_SECRET = config.get("GOOGLE_CLIENT_SECRET")
GOOGLE_REDIRECT_URI = config.get("GOOGLE_REDIRECT_URI", "http://localhost:8080/callback")

GCP_PROJECT_ID = config.get("GCP_PROJECT_ID")
GCP_LOCATION = config.get("GCP_LOCATION", "global")
ENGINE_ID = config.get("ENGINE_ID")
ASSISTANT_ID = config.get("ASSISTANT_ID", "default_assistant")

@app.route("/login")
def login():
    if not GOOGLE_CLIENT_ID or GOOGLE_CLIENT_ID.startswith("ENTER_YOUR"):
        return """
        <div style="font-family: sans-serif; padding: 2rem; max-width: 600px; margin: 0 auto; line-height: 1.5;">
            <h2 style="color: #ea4335;">❌ Setup Required</h2>
            <p>Please configure your <strong>Google Web OAuth Client Credentials</strong> in <code>config.json</code> to enable Google Login:</p>
            <ol>
                <li>Go to the <a href="https://console.cloud.google.com/apis/credentials" target="_blank">Google Cloud Credentials Console</a>.</li>
                <li>Create an <strong>OAuth client ID</strong> of type <strong>Web application</strong>.</li>
                <li>Add the Authorized Redirect URI: <code>http://localhost:8080/callback</code></li>
                <li>Copy the Client ID and Secret and paste them into <code>config.json</code> as <code>GOOGLE_CLIENT_ID</code> and <code>GOOGLE_CLIENT_SECRET</code>.</li>
                <li>Restart the server.</li>
            </ol>
        </div>
        """, 400

    # Redirect user to Google OAuth 2.0 Consent page
    state = secrets.token_hex(16)
    session["oauth_state"] = state
    
    authorization_url = (
        "https://accounts.google.com/o/oauth2/v2/auth?"
        f"client_id={GOOGLE_CLIENT_ID}&"
        f"redirect_uri={GOOGLE_REDIRECT_URI}&"
        "response_type=code&"
        "scope=openid+email+profile+https://www.googleapis.com/auth/cloud-platform&"
        f"state={state}&"
        "access_type=offline&"
        "prompt=consent"
    )
    return redirect(authorization_url)

@app.route("/callback")
def callback():
    state = request.args.get("state")
    code = request.args.get("code")
    
    if not state or state != session.get("oauth_state"):
        return "❌ Error: Invalid state parameter. Possible CSRF.", 400
        
    if not code:
        return "❌ Error: Missing authorization code from Google.", 400

    # Exchange authorization code for tokens
    token_url = "https://oauth2.googleapis.com/token"
    payload = {
        "code": code,
        "client_id": GOOGLE_CLIENT_ID,
        "client_secret": GOOGLE_CLIENT_SECRET,
        "redirect_uri": GOOGLE_REDIRECT_URI,
        "grant_type": "authorization_code"
    }
    
    response = requests.post(token_url, data=payload)
    if response.status_code != 200:
        return f"❌ Token exchange failed: {response.text}", 400
        
    token_data = response.json()
    access_token = token_data.get("access_token")
    
    # Get user email info
    userinfo_url = "https://www.googleapis.com/oauth2/v3/userinfo"
    headers = {"Authorization": f"Bearer {access_token}"}
    userinfo_resp = requests.get(userinfo_url, headers=headers)
    
    if userinfo_resp.status_code == 200:
        user_info = userinfo_resp.json()
        session["user_email"] = user_info.get("email")
        session["user_name"] = user_info.get("name")
        session["user_picture"] = user_info.get("picture")
        
    session["access_token"] = access_token
    session.pop("oauth_state", None)
    
    # Save the token and email to a local session file for CLI tools
    try:
        session_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "session_token.json")
        with open(session_file, "w") as sf:
            json.dump({
                "access_token": access_token,
                "user_email": session.get("user_email")
            }, sf, indent=2)
        print(f"💾 Saved active session to {session_file}")
    except Exception as e:
        print(f"⚠️ Failed to save session token: {e}")
    
    return redirect("/")

@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")

@app.route("/")
def index():
    if "access_token" not in session:
        return redirect("/login")
    return render_template(
        "index.html", 
        user_name=session.get("user_name", "User"),
        user_email=session.get("user_email", ""),
        user_picture=session.get("user_picture", ""),
        engine_id=ENGINE_ID
    )

@app.route("/api/query")
def query():
    if "access_token" not in session:
        return Response("Unauthorized", status=401)
        
    user_query = request.args.get("q")
    if not user_query:
        return jsonify({"error": "Empty query"}), 400
        
    access_token = session["access_token"]
    user_email = session.get("user_email")
    
    # Set up endpoint URL
    endpoint_prefix = f"{GCP_LOCATION}-" if GCP_LOCATION != "global" else ""
    assistant_name = f"projects/{GCP_PROJECT_ID}/locations/{GCP_LOCATION}/collections/default_collection/engines/{ENGINE_ID}/assistants/{ASSISTANT_ID}"
    url = f"https://{endpoint_prefix}discoveryengine.googleapis.com/v1alpha/{assistant_name}:streamAssist"
    
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json",
        "X-Goog-User-Project": GCP_PROJECT_ID
    }
    
    # Inject user email header if available (simulating IAP for extra safety)
    if user_email:
        headers["X-Goog-Authenticated-User-Email"] = f"accounts.google.com:{user_email}"

    body = {
        "query": {
            "text": user_query
        }
    }

    def generate():
        try:
            print(f"📡 Web App Calling Discovery Engine API:\nURL: {url}\nHeaders: {headers}\nBody: {json.dumps(body)}")
            # We request with stream=True to process output line-by-line
            response = requests.post(url, headers=headers, json=body, stream=True)
            print(f"📡 Discovery Engine API Response Status: {response.status_code}")
            
            if response.status_code != 200:
                error_msg = f"API Error {response.status_code}: {response.text}"
                print(f"❌ {error_msg}")
                yield f"data: {json.dumps({'error': error_msg})}\n\n"
                return

            print("📡 Stream connected! Reading response stream...")
            parser = StreamJsonParser()
            for chunk in response.iter_content(chunk_size=512, decode_unicode=True):
                if not chunk:
                    continue
                
                # Feed chunk to our streaming parser to extract complete JSON objects
                parsed_objects = parser.feed(chunk)
                for data in parsed_objects:
                    if not isinstance(data, dict):
                        continue

                    # Case A: planStep chunks
                    if "planStep" in data and "parts" in data["planStep"]:
                        for part in data["planStep"]["parts"]:
                            if isinstance(part, dict) and "text" in part:
                                txt = part['text']
                                print(f"📡 Yielding planStep text: {repr(txt)}")
                                yield f"data: {json.dumps({'text': txt})}\n\n"

                    # Case B: answer chunks
                    elif "answer" in data and "replies" in data["answer"]:
                        for reply in data["answer"]["replies"]:
                            if "groundedContent" in reply and "content" in reply["groundedContent"]:
                                content_obj = reply["groundedContent"]["content"]
                                if "text" in content_obj and not content_obj.get("thought", False):
                                    txt = content_obj['text']
                                    print(f"📡 Yielding answer text: {repr(txt)}")
                                    yield f"data: {json.dumps({'text': txt})}\n\n"
            # Signal end of stream
            print("📡 SSE Stream Finished. Sending end signal...")
            yield "event: end\ndata: {}\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'error': str(e)})}\n\n"

    response_headers = {
        'Cache-Control': 'no-cache',
        'X-Accel-Buffering': 'no',
        'Connection': 'keep-alive'
    }
    return Response(generate(), mimetype="text/event-stream", headers=response_headers)

if __name__ == "__main__":
    print(f"🚀 Launching Gemini Enterprise Web App Wrapper on http://localhost:8080")
    app.run(host="localhost", port=8080, debug=True)
