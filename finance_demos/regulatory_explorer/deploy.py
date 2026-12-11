# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Deploy or update Cymbal Bank Regulatory Explorer on Vertex AI Agent Engine."""

from __future__ import annotations

import copy
import json
import os
import sys

import vertexai
from absl import app, flags
from dotenv import load_dotenv

load_dotenv()

from google.adk.artifacts import GcsArtifactService
from google.api_core import exceptions as google_exceptions
from vertexai import agent_engines
from vertexai.preview.reasoning_engines import AdkApp

AGENT_WHL_FILEPATH = "dist/regulatory_explorer-0.1.0-py3-none-any.whl"

FLAGS = flags.FLAGS
flags.DEFINE_string(
    "update_agent",
    None,
    "Existing Agent Engine resource name or ID to update.",
)

_env_vars: dict[str, str] = {}

_RESERVED_AGENT_ENGINE_ENV_VARS = (
    "GOOGLE_CLOUD_PROJECT",
    "GOOGLE_CLOUD_LOCATION",
    "GOOGLE_GENAI_USE_VERTEXAI",
)


def _get_env_vars() -> dict[str, str]:
    """Read required deployment and runtime environment variables."""
    if not _env_vars:
        load_dotenv()
        env_var_keys = [
            "GOOGLE_CLOUD_PROJECT",
            "GOOGLE_CLOUD_LOCATION",
            "GOOGLE_CLOUD_BUCKET_AGENTDEPLOYMENT",
            "GOOGLE_CLOUD_BUCKET_ARTIFACTS",
            "GOOGLE_GENAI_USE_VERTEXAI",
            "AGENT_DATASTORE_ID",
            "AGENT_MODEL",
            "DEMO_AGENT_DISPLAY_NAME",
            "AGENT_VERSION",
        ]
        for key in env_var_keys:
            if value := os.environ.get(key):
                _env_vars[key] = value
        print(f"Loaded environment variables: {json.dumps(_env_vars)}")
    return _env_vars


def get_artifact_service() -> GcsArtifactService:
    """Build the GCS artifact service for the configured artifacts bucket."""
    return GcsArtifactService(
        bucket_name=_get_env_vars()["GOOGLE_CLOUD_BUCKET_ARTIFACTS"]
    )


def _prepare_runtime_env() -> tuple[dict[str, str], dict[str, str]]:
    """Return full env dict and Agent Engine runtime env without reserved keys."""
    full_env = copy.deepcopy(_get_env_vars())
    runtime_env = copy.deepcopy(full_env)
    for reserved_key in _RESERVED_AGENT_ENGINE_ENV_VARS:
        runtime_env.pop(reserved_key, None)
    return full_env, runtime_env


def _require_wheel() -> None:
    """Confirm the built wheel file exists before deployment."""
    if not os.path.exists(AGENT_WHL_FILEPATH):
        raise FileNotFoundError(
            f"Agent wheel file not found: {AGENT_WHL_FILEPATH}. "
            "Run `python -m build --wheel --no-isolation` first."
        )


def _create() -> None:
    """Create a new Vertex AI Agent Engine deployment."""
    from compliance.agent import root_agent

    full_env, runtime_env = _prepare_runtime_env()
    adk_app = AdkApp(
        agent=root_agent,
        enable_tracing=False,
        artifact_service_builder=get_artifact_service,
        env_vars=full_env,
    )
    adk_app.set_up()
    _require_wheel()

    display_name = runtime_env.get("DEMO_AGENT_DISPLAY_NAME", "Cymbal Regulatory Explorer")
    version = full_env.get("AGENT_VERSION", "0.1.0")

    print("\nCreating Vertex AI Agent Engine deployment...")
    remote_agent = agent_engines.create(
        adk_app,
        requirements=[AGENT_WHL_FILEPATH],
        extra_packages=[AGENT_WHL_FILEPATH],
        env_vars=runtime_env,
        display_name=display_name,
        description=f"{root_agent.description} [Version: {version}].",
    )
    print(f"\nCreated Agent Engine resource: {remote_agent.resource_name}")


def _update(agent_to_update: str) -> None:
    """Update an existing Vertex AI Agent Engine deployment."""
    from compliance.agent import root_agent

    full_env, runtime_env = _prepare_runtime_env()
    adk_app = AdkApp(
        agent=root_agent,
        enable_tracing=False,
        artifact_service_builder=get_artifact_service,
        env_vars=full_env,
    )
    adk_app.set_up()
    _require_wheel()

    display_name = runtime_env.get("DEMO_AGENT_DISPLAY_NAME", "Cymbal Regulatory Explorer")
    version = full_env.get("AGENT_VERSION", "0.1.0")

    print(f"\nUpdating Agent Engine deployment: {agent_to_update}")
    existing_agent = agent_engines.AgentEngine(agent_to_update)
    remote_agent = existing_agent.update(
        agent_engine=adk_app,
        requirements=[AGENT_WHL_FILEPATH],
        extra_packages=[AGENT_WHL_FILEPATH],
        env_vars=runtime_env,
        display_name=display_name,
        description=f"{root_agent.description} [Version: {version}].",
    )
    print(f"\nUpdated Agent Engine resource: {remote_agent.resource_name}")


def main(argv: list[str]) -> None:  # pylint: disable=unused-argument
    """Entrypoint for create and update deployment flows."""
    try:
        env = _get_env_vars()
        vertexai.init(
            project=env["GOOGLE_CLOUD_PROJECT"],
            location=env["GOOGLE_CLOUD_LOCATION"],
            staging_bucket=f"gs://{env['GOOGLE_CLOUD_BUCKET_AGENTDEPLOYMENT']}",
        )
        if FLAGS.update_agent:
            _update(FLAGS.update_agent)
        else:
            _create()
    except google_exceptions.GoogleAPICallError as exc:
        print(f"\nGoogle API call failed: {exc}", file=sys.stderr)
        raise
    except Exception as exc:
        print(f"\nDeployment failed: {exc}", file=sys.stderr)
        raise


if __name__ == "__main__":
    app.run(main)
