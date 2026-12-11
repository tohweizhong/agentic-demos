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

"""Multi-agent ADK application for Cymbal Bank FP&A Variance and Forecast Copilot."""

from __future__ import annotations

import logging

from google.adk.agents.llm_agent import Agent
from google.adk.tools import VertexAiSearchTool, google_search
from google.adk.tools.agent_tool import AgentTool

from fpa.config import AgentSettings
from fpa.prompts import (
    CFO_PACK_PROMPT,
    MACRO_CONTEXT_PROMPT,
    MEMO_RETRIEVAL_PROMPT,
    POLICY_VARIANCE_PROMPT,
    ROOT_ORCHESTRATOR_PROMPT,
    SCENARIO_MODEL_PROMPT,
    VARIANCE_QUERY_PROMPT,
)
from fpa.tools.bigquery_fpa import (
    get_account_breakdown,
    get_opex_vendor_drivers,
    get_quarter_bu_variance,
    get_revenue_drivers_summary,
    list_available_scenarios,
)
from fpa.tools.scenario_math import simulate_pnl_shock

logger = logging.getLogger(__name__)
agent_settings = AgentSettings()

# 1. Variance Query Agent (BigQuery SQL tools)
variance_query_agent = Agent(
    name="variance_query_agent",
    model=agent_settings.model,
    description="Query BigQuery for Cymbal Bank actuals, budgets, variances, vendor opex drivers, and revenue drivers.",
    instruction=VARIANCE_QUERY_PROMPT,
    tools=[
        get_quarter_bu_variance,
        get_account_breakdown,
        get_opex_vendor_drivers,
        get_revenue_drivers_summary,
    ],
)

# 2. Memo Retrieval Agent (Vertex AI Search built-in tool isolated on its own sub-agent)
memo_retrieval_agent = Agent(
    name="memo_retrieval_agent",
    model=agent_settings.model,
    description="Retrieve internal Cymbal Bank FP&A memos, budget assumptions, fee schedule, and CFO style guide.",
    instruction=MEMO_RETRIEVAL_PROMPT,
    tools=[VertexAiSearchTool(data_store_id=agent_settings.datastore_id)],
)

# 3. Policy and Forecast Audit Agent (cross-checks draft memos against budget caps and fee schedule)
policy_variance_agent = Agent(
    name="policy_variance_agent",
    model=agent_settings.model,
    description="Audit Q1 forecast drafts against approved quarterly opex caps and Cymbal Fee Schedule.docx.",
    instruction=POLICY_VARIANCE_PROMPT,
    tools=[
        AgentTool(agent=memo_retrieval_agent),
        AgentTool(agent=variance_query_agent),
    ],
)

# 4. Scenario Model Agent (deterministic Python sensitivity math backed by BigQuery baselines)
scenario_model_agent = Agent(
    name="scenario_model_agent",
    model=agent_settings.model,
    description="Simulate NIM bps shocks, earning-asset volume shifts, and opex shocks across business units.",
    instruction=SCENARIO_MODEL_PROMPT,
    tools=[
        simulate_pnl_shock,
        list_available_scenarios,
        get_revenue_drivers_summary,
    ],
)

# 5. Macro Context Agent (Google Search built-in tool isolated on its own sub-agent)
macro_context_agent = Agent(
    name="macro_context_agent",
    model=agent_settings.model,
    description="Search live central bank policy rates, macro indicators, and banking sector news.",
    instruction=MACRO_CONTEXT_PROMPT,
    tools=[google_search],
)

# 6. CFO Pack Agent (structured executive variance brief and action items)
cfo_pack_agent = Agent(
    name="cfo_pack_agent",
    model=agent_settings.model,
    description="Draft a structured CFO variance brief with Markdown tables, scenario impacts, and owner actions.",
    instruction=CFO_PACK_PROMPT,
    tools=[
        AgentTool(agent=variance_query_agent),
        AgentTool(agent=memo_retrieval_agent),
        AgentTool(agent=scenario_model_agent),
    ],
)


def create_fpa_copilot_agent() -> Agent:
    """Create the root Cymbal Bank FP&A Variance and Forecast Copilot agent."""
    return Agent(
        name=agent_settings.agent_name,
        model=agent_settings.model,
        description=agent_settings.agent_description,
        instruction=ROOT_ORCHESTRATOR_PROMPT,
        tools=[
            AgentTool(agent=variance_query_agent),
            AgentTool(agent=memo_retrieval_agent),
            AgentTool(agent=policy_variance_agent),
            AgentTool(agent=scenario_model_agent),
            AgentTool(agent=macro_context_agent),
            AgentTool(agent=cfo_pack_agent),
        ],
    )


agent = create_fpa_copilot_agent()
root_agent = agent
__all__ = ["agent", "root_agent", "create_fpa_copilot_agent"]
