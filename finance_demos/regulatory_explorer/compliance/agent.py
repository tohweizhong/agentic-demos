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

"""Multi-agent ADK application for Cymbal Bank Regulatory Explorer."""

from __future__ import annotations

import logging

from google.adk.agents.llm_agent import Agent
from google.adk.tools import VertexAiSearchTool, google_search
from google.adk.tools.agent_tool import AgentTool

from compliance.config import agent_settings
from compliance.prompts import (
    DISCREPANCY_AUDIT_INSTRUCTION,
    POLICY_RETRIEVAL_INSTRUCTION,
    REGULATORY_FEED_INSTRUCTION,
    REMEDIATION_PLAN_INSTRUCTION,
    ROOT_ORCHESTRATOR_INSTRUCTION,
    RULE_MAPPING_INSTRUCTION,
    WEB_SEARCH_INSTRUCTION,
)
from compliance.tools.regulatory_feed import (
    get_finra_notice_rules,
    get_finra_rule_summary,
    list_recent_finra_notices,
)

logger = logging.getLogger(__name__)

# 1. Regulatory Feed Agent (custom FINRA HTML parser tools only)
regulatory_feed_agent = Agent(
    name="regulatory_feed_agent",
    model=agent_settings.model,
    description=(
        "Fetch recent public FINRA regulatory notices, extract rule citations "
        "from notices, and retrieve FINRA rule summaries."
    ),
    instruction=REGULATORY_FEED_INSTRUCTION,
    tools=[
        list_recent_finra_notices,
        get_finra_notice_rules,
        get_finra_rule_summary,
    ],
)

# 2. Policy Retrieval Agent (isolated VertexAiSearchTool ONLY)
policy_retrieval_agent = Agent(
    name="policy_retrieval_agent",
    model=agent_settings.model,
    description=(
        "Search internal Cymbal Bank compliance documents, policies, bylaws, "
        "fee schedules, WSP manual, and rule index."
    ),
    instruction=POLICY_RETRIEVAL_INSTRUCTION,
    tools=[VertexAiSearchTool(data_store_id=agent_settings.datastore_id)],
)

# 3. Rule Mapping Agent (maps FINRA rules/notices to internal Cymbal Bank policies)
rule_mapping_agent = Agent(
    name="rule_mapping_agent",
    model=agent_settings.model,
    description=(
        "Map FINRA rules and regulatory notices to Cymbal Bank internal policies "
        "and identify coverage gaps."
    ),
    instruction=RULE_MAPPING_INSTRUCTION,
    tools=[
        AgentTool(agent=policy_retrieval_agent),
        AgentTool(agent=regulatory_feed_agent),
    ],
)

# 4. Discrepancy Audit Agent (cross-document contradiction and policy conflict audit)
discrepancy_audit_agent = Agent(
    name="discrepancy_audit_agent",
    model=agent_settings.model,
    description=(
        "Audit Cymbal Bank compliance documents for cross-document conflicts, "
        "including AML retention mismatches and fee schedule contradictions."
    ),
    instruction=DISCREPANCY_AUDIT_INSTRUCTION,
    tools=[
        AgentTool(agent=policy_retrieval_agent),
    ],
)

# 5. Remediation Plan Agent (produces Markdown remediation table with owners and work items)
remediation_plan_agent = Agent(
    name="remediation_plan_agent",
    model=agent_settings.model,
    description=(
        "Build a prioritized Markdown compliance remediation plan with owners, "
        "target documents, and verification checks."
    ),
    instruction=REMEDIATION_PLAN_INSTRUCTION,
    tools=[
        AgentTool(agent=rule_mapping_agent),
        AgentTool(agent=discrepancy_audit_agent),
    ],
)

# 6. Web Search Agent (isolated google_search built-in tool ONLY)
web_search_agent = Agent(
    name="web_search_agent",
    model=agent_settings.model,
    description=(
        "Search live public web sources for banking compliance news, FinCEN "
        "advisories, and regulatory updates."
    ),
    instruction=WEB_SEARCH_INSTRUCTION,
    tools=[google_search],
)


def create_regulatory_explorer_agent() -> Agent:
    """Create the root Cymbal Bank Regulatory Explorer orchestrator agent."""
    return Agent(
        name=agent_settings.agent_name,
        model=agent_settings.model,
        description=agent_settings.description,
        instruction=ROOT_ORCHESTRATOR_INSTRUCTION,
        tools=[
            AgentTool(agent=regulatory_feed_agent),
            AgentTool(agent=policy_retrieval_agent),
            AgentTool(agent=rule_mapping_agent),
            AgentTool(agent=discrepancy_audit_agent),
            AgentTool(agent=remediation_plan_agent),
            AgentTool(agent=web_search_agent),
        ],
    )


agent = create_regulatory_explorer_agent()
root_agent = agent
__all__ = [
    "agent",
    "root_agent",
    "create_regulatory_explorer_agent",
    "regulatory_feed_agent",
    "policy_retrieval_agent",
    "rule_mapping_agent",
    "discrepancy_audit_agent",
    "remediation_plan_agent",
    "web_search_agent",
]
