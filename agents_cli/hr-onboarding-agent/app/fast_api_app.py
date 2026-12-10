# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
import os
from urllib.parse import quote

import google.auth
from fastapi import FastAPI
from google.adk.cli.fast_api import get_fast_api_app
from google.cloud import logging as google_cloud_logging

from app.app_utils.telemetry import setup_telemetry
from app.app_utils.typing import Feedback
from pydantic import BaseModel
from google.adk.sessions.database_session_service import DatabaseSessionService
from google.adk.runners import Runner
from app.agent import app as adk_app
from google.genai import types
from app.resume_handler import OnboardingResumeHandler

setup_telemetry()
_, project_id = google.auth.default()
logging_client = google_cloud_logging.Client()
logger = logging_client.logger(__name__)
allow_origins = (
    os.getenv("ALLOW_ORIGINS", "").split(",") if os.getenv("ALLOW_ORIGINS") else None
)

# Artifact bucket for ADK (created by Terraform, passed via env var)
logs_bucket_name = os.environ.get("LOGS_BUCKET_NAME")

AGENT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Cloud SQL session configuration
db_user = os.environ.get("DB_USER", "postgres")
db_name = os.environ.get("DB_NAME", "postgres")
db_pass = os.environ.get("DB_PASS")
instance_connection_name = os.environ.get("INSTANCE_CONNECTION_NAME")

session_service_uri = "sqlite+aiosqlite:///sessions.db"
if instance_connection_name and db_pass:
    # Use Unix socket for Cloud SQL
    # URL-encode username and password to handle special characters (e.g., '[', '?', '#', '$')
    # These characters can cause URL parsing errors, especially '[' which triggers IPv6 validation
    encoded_user = quote(db_user, safe="")
    encoded_pass = quote(db_pass, safe="")
    # URL-encode the connection name to prevent colons from being misinterpreted
    encoded_instance = instance_connection_name.replace(":", "%3A")

    session_service_uri = (
        f"postgresql+asyncpg://{encoded_user}:{encoded_pass}@"
        f"/{db_name}"
        f"?host=/cloudsql/{encoded_instance}"
    )

artifact_service_uri = f"gs://{logs_bucket_name}" if logs_bucket_name else None

app: FastAPI = get_fast_api_app(
    agents_dir=AGENT_DIR,
    web=True,
    artifact_service_uri=artifact_service_uri,
    allow_origins=allow_origins,
    session_service_uri=session_service_uri,
    otel_to_cloud=True,
)
app.title = "hr-onboarding-agent"
app.description = "API for interacting with the Agent hr-onboarding-agent"


@app.post("/feedback")
def collect_feedback(feedback: Feedback) -> dict[str, str]:
    """Collect and log feedback.

    Args:
        feedback: The feedback data to log

    Returns:
        Success message
    """
    logger.log_struct(feedback.model_dump(), severity="INFO")
    return {"status": "success"}


class WebhookPayload(BaseModel):
    user_id: str
    session_id: str
    tracking_id: str | None = None


@app.post("/webhooks/document-signed")
async def webhook_document_signed(payload: WebhookPayload) -> dict[str, int | str]:
    """Webhook endpoint for document signature."""
    session_service = DatabaseSessionService(db_url=session_service_uri)
    runner = Runner(
        app=adk_app,
        session_service=session_service,
    )
    handler = OnboardingResumeHandler(runner=runner)
    await handler.receive_signed_documents_callback(
        user_id=payload.user_id, session_id=payload.session_id
    )
    return {"status": "success", "processed_events": 1}


@app.post("/webhooks/hardware-delivered")
async def webhook_hardware_delivered(payload: WebhookPayload) -> dict[str, int | str]:
    """Webhook endpoint for hardware delivery confirmation."""
    session_service = DatabaseSessionService(db_url=session_service_uri)
    runner = Runner(
        app=adk_app,
        session_service=session_service,
    )
    events = []
    async for event in runner.run_async(
        user_id=payload.user_id,
        session_id=payload.session_id,
        state_delta={"hardware_tracking_id": payload.tracking_id},
        new_message=types.Content(
            role="user",
            parts=[
                types.Part.from_text(
                    text=f"[SYSTEM_SIGNAL: Hardware Delivered {payload.tracking_id or ''}]"
                )
            ],
        ),
    ):
        events.append(event)
    return {"status": "success", "processed_events": len(events)}


# Main execution
if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
