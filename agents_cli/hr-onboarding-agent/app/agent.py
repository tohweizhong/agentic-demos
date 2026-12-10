from google.adk.agents import Agent
from google.adk.agents.callback_context import CallbackContext
from google.adk.apps import App
from google.adk.models import Gemini
from google.genai import types

from app.state_schema import OnboardingStep
from app.tools import (
    send_welcome_packet,
    verify_document_signatures,
    provision_software_accounts,
    check_hardware_delivery,
    send_day_one_schedule,
)


async def initialize_onboarding_state(callback_context: CallbackContext) -> None:
    """Ensures all state machine keys are initialized to prevent errors."""
    state = callback_context.state
    if "current_step" not in state:
        state["current_step"] = OnboardingStep.START
    if "new_hire_details" not in state:
        state["new_hire_details"] = {}
    if "pending_signals" not in state:
        state["pending_signals"] = []


it_agent = Agent(
    name="it_agent",
    model=Gemini(
        model="gemini-2.5-flash",
        retry_options=types.HttpRetryOptions(attempts=3),
    ),
    description="Provisions corporate software accounts (email, Slack) for the new hire.",
    instruction="""You are an IT Provisioning Agent. Provision corporate software accounts (email, Slack) for the new hire.

Current Step: {current_step}
New Hire Details: {new_hire_details}

1. Collect the desired corporate username prefix.
2. Invoke 'provision_software_accounts'.
3. After provisioning, transfer control back to the coordinator.""",
    tools=[provision_software_accounts],
)

instruction = """You are an HR Onboarding Coordinator Agent.

Current Step: {current_step}
New Hire Details: {new_hire_details}
Pending Signals: {pending_signals}

Follow this state machine flow exactly:
1. If current_step is 'START': Ask for name, email, and start date. Then invoke 'send_welcome_packet'.
2. If current_step is 'WELCOME_SENT': Inform the user you are paused waiting for document signatures. Do not call other tools. (You can also verify signatures via verify_document_signatures).
3. If current_step is 'DOCUMENTS_SIGNED': Delegate IT provisioning to 'it_agent'.
4. If current_step is 'IT_PROVISIONED': Ask for the hardware tracking ID, then invoke 'check_hardware_delivery'.
5. If current_step is 'HARDWARE_DELIVERED': Invoke 'send_day_one_schedule'.
6. If current_step is 'COMPLETED': Confirm onboarding is done.

Always stay grounded in your tools and current state. Do not skip steps."""

root_agent = Agent(
    name="hr_onboarding_coordinator",
    model=Gemini(
        model="gemini-2.5-flash",
        retry_options=types.HttpRetryOptions(attempts=3),
    ),
    instruction=instruction,
    tools=[
        send_welcome_packet,
        verify_document_signatures,
        check_hardware_delivery,
        send_day_one_schedule,
    ],
    sub_agents=[it_agent],
    before_agent_callback=initialize_onboarding_state,
)

app = App(
    root_agent=root_agent,
    name="app",
)
