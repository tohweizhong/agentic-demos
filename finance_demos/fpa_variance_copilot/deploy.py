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

"""Deploy or update Cymbal FP&A Variance and Forecast Copilot on Vertex AI Agent Engine."""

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

AGENT_WHL_FILEPATH = "dist/fpa_variance_copilot-0.1.0-py3-none-any.whl"

FLAGS = flags.FLAGS
flags.DEFINE_string("update_agent", None, "Existing Agent Engine resource name or ID to update.")

_env_vars: dict[str, str] = {}


def _get_env_vars() -> dict[str, str]:
    if not _env_vars:
        load_dotenv()
        env_var_keys = [
            "GOOGLE_CLOUD_PROJECT",
            "GOOGLE_CLOUD_LOCATION",
            "GOOGLE_CLOUD_BUCKET_AGENTDEPLOYMENT",
            "GOOGLE_CLOUD_BUCKET_ARTIFACTS",
            "DEMO_AGENT_DISPLAY_NAME",
            "DEMO_COMPANY_NAME",
            "GOOGLE_GENAI_USE_VERTEXAI",
            "AGENT_VERSION",
            "AGENT_DATASTORE_ID",
            "AGENT_MODEL",
            "BIGQUERY_PROJECT",
            "BIGQUERY_DATASET",
            "IS_DEBUG_ON",
        ]
        for key in env_var_keys:
            if value := os.environ.get(key):
                _env_vars[key] = value
        print(f"env vars: {json.dumps(_env_vars)}")
    return _env_vars


def get_artifact_service() -> GcsArtifactService:
    """Create GCS artifact service using configured artifacts bucket."""
    return GcsArtifactService(
        bucket_name=_get_env_vars()["GOOGLE_CLOUD_BUCKET_ARTIFACTS"]
    )


def _prepare_runtime_env() -> tuple[dict[str, str], dict[str, str]]:
    full_env = copy.deepcopy(_get_env_vars())
    runtime_env = copy.deepcopy(full_env)
    # Vertex AI Agent Engine reserves GOOGLE_CLOUD_PROJECT, GOOGLE_CLOUD_LOCATION, GOOGLE_GENAI_USE_VERTEXAI.
    for reserved in ("GOOGLE_CLOUD_PROJECT", "GOOGLE_CLOUD_LOCATION", "GOOGLE_GENAI_USE_VERTEXAI"):
        runtime_env.pop(reserved, None)
    return full_env, runtime_env


def _create() -> None:
    from fpa.agent import root_agent

    full_env, runtime_env = _prepare_runtime_env()
    adk_app = AdkApp(
        agent=root_agent,
        enable_tracing=False,
        artifact_service_builder=get_artifact_service,
        env_vars=full_env,
    )
    adk_app.set_up()

    if not os.path.exists(AGENT_WHL_FILEPATH):
        raise FileNotFoundError(
            f"Agent wheel file not found: {AGENT_WHL_FILEPATH}. Run `python -m build --wheel --no-isolation`."
        )

    print("\nCreating Agent Engine deployment...")
    remote_agent = agent_engines.create(
        adk_app,
        requirements=[AGENT_WHL_FILEPATH],
        extra_packages=[AGENT_WHL_FILEPATH],
        env_vars=runtime_env,
        display_name=runtime_env["DEMO_AGENT_DISPLAY_NAME"],
        description=f"{root_agent.description} [Version: {full_env['AGENT_VERSION']}].",
    )
    print(f"\nSuccessfully created agent: {remote_agent.resource_name}")


def _update(agent_to_update: str) -> None:
    from fpa.agent import root_agent

    full_env, runtime_env = _prepare_runtime_env()
    adk_app = AdkApp(
        agent=root_agent,
        enable_tracing=False,
        artifact_service_builder=get_artifact_service,
        env_vars=full_env,
    )
    adk_app.set_up()

    if not os.path.exists(AGENT_WHL_FILEPATH):
        raise FileNotFoundError(
            f"Agent wheel file not found: {AGENT_WHL_FILEPATH}. Run `python -m build --wheel --no-isolation`."
        )

    print(f"\nUpdating Agent Engine deployment: {agent_to_update}")
    existing_agent = agent_engines.AgentEngine(agent_to_update)
    remote_agent = existing_agent.update(
        agent_engine=adk_app,
        requirements=[AGENT_WHL_FILEPATH],
        extra_packages=[AGENT_WHL_FILEPATH],
        env_vars=runtime_env,
        display_name=runtime_env["DEMO_AGENT_DISPLAY_NAME"],
        description=f"{root_agent.description} [Version: {full_env['AGENT_VERSION']}].",
    )
    print(f"\nSuccessfully updated agent: {remote_agent.resource_name}")


def main(argv: list[str]) -> None:  # pylint: disable=unused-argument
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
        print(f"\nGoogle API Call Error: {exc}", file=sys.stderr)
        raise
    except Exception as exc:
        print(f"\nDeployment failed: {exc}", file=sys.stderr)
        raise


if __name__ == "__main__":
    app.run(main)
