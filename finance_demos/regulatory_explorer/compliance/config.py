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

"""Configuration settings for Cymbal Bank Regulatory Explorer."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class AgentSettings(BaseSettings):
    """Runtime configuration loaded from AGENT_-prefixed environment variables."""

    model_config = SettingsConfigDict(
        env_prefix="AGENT_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    agent_name: str = "cymbal_regulatory_explorer"
    model: str = "gemini-2.5-flash"
    datastore_id: str = ""
    description: str = (
        "Multi-agent compliance assistant for Cymbal Bank regulatory tracking, "
        "policy retrieval, rule mapping, cross-document discrepancy audits, and "
        "remediation planning."
    )


agent_settings = AgentSettings()
