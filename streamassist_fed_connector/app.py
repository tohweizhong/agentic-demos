import json
import subprocess
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from streamassist import StreamAssistClient

app = FastAPI()

# Load configuration
with open("config.json", "r") as f:
    config = json.load(f)

project_id = config["gcp"]["project_id"]
location = config["gcp"]["location"]
engine_id = config["gcp"]["engine_id"]

# Initialize StreamAssistClient
client = StreamAssistClient(
    project_id=project_id,
    location=location,
    engine_id=engine_id
)

class AuthorizeRequest(BaseModel):
    connectorId: str
    code: str
    state: str

class SearchRequest(BaseModel):
    query: str

@app.get("/")
def read_index():
    try:
        with open("index.html", "r") as f:
            html_content = f.read()
        return HTMLResponse(content=html_content, status_code=200)
    except FileNotFoundError:
        return HTMLResponse(content="<h1>index.html not found</h1>", status_code=404)

@app.get("/api/get-gcloud-token")
def get_gcloud_token():
    try:
        token_process = subprocess.run(
            ["gcloud", "auth", "print-access-token"],
            capture_output=True,
            text=True,
            check=True
        )
        token = token_process.stdout.strip()
        return {"token": token}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch gcloud token: {str(e)}")

@app.get("/api/connectors/jira")
def get_jira_connector(authorization: str = Header(None)):
    if not authorization:
        raise HTTPException(status_code=401, detail="Missing Authorization Header")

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
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/connectors/authorize")
def authorize_connector(req: AuthorizeRequest, authorization: str = Header(None)):
    if not authorization:
        raise HTTPException(status_code=401, detail="Missing Authorization Header")
    if req.connectorId != "jira":
        raise HTTPException(status_code=400, detail="Only 'jira' connector is supported")

    user_token = authorization.replace("Bearer ", "")

    try:
        client.publish_oauth_tokens(
            connector_id="jira",
            auth_code=req.code,
            state=req.state,
            credentials=user_token
        )
        return {"status": "CONNECTED"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/search")
def search(req: SearchRequest, authorization: str = Header(None)):
    if not authorization:
        raise HTTPException(status_code=401, detail="Missing Authorization Header")

    user_token = authorization.replace("Bearer ", "")

    try:
        results = client.query(query_text=req.query, credentials=user_token)
        return results
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
