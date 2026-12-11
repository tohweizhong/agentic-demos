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

"""Configuration settings for Cymbal FP&A Variance and Forecast Copilot."""

from __future__ import annotations

import os
from pydantic import Field
from pydantic_settings import BaseSettings


class AgentSettings(BaseSettings):
    """Agent configuration settings loaded from environment variables."""

    agent_name: str = Field(
        default="cymbal_fpa_copilot",
        description="Valid ADK identifier for the root FP&A agent.",
    )
    agent_description: str = Field(
        default=(
            "Analyze Cymbal Bank actuals against budget variances in BigQuery, explain root causes "
            "from internal FP&A memos, audit forecast policy compliance, and simulate NIM scenarios."
        ),
        description="Description shown in Agent Engine and Gemini Enterprise.",
    )
    model: str = Field(
        default="gemini-2.5-flash",
        description="Vertex AI Gemini model ID (set via AGENT_MODEL).",
    )
    datastore_id: str = Field(
        default="",
        description="Vertex AI Search datastore resource URI (set via AGENT_DATASTORE_ID).",
    )

    class Config:
        env_prefix = "AGENT_"
        env_file = ".env"
        case_sensitive = False
        extra = "ignore"


def get_bigquery_project() -> str:
    """Resolve the active BigQuery project ID at runtime."""
    return (
        os.environ.get("BIGQUERY_PROJECT")
        or os.environ.get("GOOGLE_CLOUD_PROJECT")
        or ""
    )


def get_bigquery_dataset() -> str:
    """Resolve the active BigQuery dataset ID at runtime."""
    return os.environ.get("BIGQUERY_DATASET", "cymbal_fpa_2026")
