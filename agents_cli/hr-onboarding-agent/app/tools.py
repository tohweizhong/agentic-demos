import logging
from google.adk.tools import FunctionTool
from google.adk.tools.tool_context import ToolContext
from app.state_schema import OnboardingStep

logger = logging.getLogger(__name__)


@FunctionTool
def send_welcome_packet(
    name: str, email: str, start_date: str, tool_context: ToolContext
) -> dict:
    """Sends the welcome packet and transitions to WELCOME_SENT.

    Args:
        name: New hire full name.
        email: New hire email address.
        start_date: New hire start date.
        tool_context: Session execution context.

    Returns:
        Dictionary with status and message.
    """
    logger.info(f"Sending welcome packet to {name} ({email})")
    state = tool_context.state
    state["new_hire_details"] = {
        "name": name,
        "email": email,
        "start_date": start_date,
    }
    state["current_step"] = OnboardingStep.WELCOME_SENT
    state["pending_signals"] = ["document_signed"]

    return {
        "status": "success",
        "message": f"Welcome packet sent to {name} ({email}). Documents pending signature.",
    }


@FunctionTool
def verify_document_signatures(tool_context: ToolContext) -> str:
    """Verifies that onboarding documents have been signed and advances state to DOCUMENTS_SIGNED.

    Args:
        tool_context: Session execution context.

    Returns:
        Confirmation message.
    """
    tool_context.state["current_step"] = OnboardingStep.DOCUMENTS_SIGNED
    return f"Documents signed successfully. Onboarding advanced to step: {OnboardingStep.DOCUMENTS_SIGNED}"


@FunctionTool
def provision_it_accounts(email: str, tool_context: ToolContext) -> str:
    """Provisions IT accounts and corporate email for the new hire and updates state to IT_PROVISIONED.

    Args:
        email: New hire email.
        tool_context: Session execution context.

    Returns:
        Confirmation message.
    """
    logger.info(f"Provisioning IT accounts for {email}")
    tool_context.state["current_step"] = OnboardingStep.IT_PROVISIONED
    return f"IT resources provisioned for {email}. Onboarding advanced to step: {OnboardingStep.IT_PROVISIONED}"


@FunctionTool
def check_hardware_delivery(tracking_id: str, tool_context: ToolContext) -> str:
    """Checks hardware delivery status and updates state to HARDWARE_DELIVERED upon confirmation.

    Args:
        tracking_id: Hardware shipment tracking ID.
        tool_context: Session execution context.

    Returns:
        Confirmation message.
    """
    logger.info(f"Checking hardware delivery for tracking ID: {tracking_id}")
    tool_context.state["current_step"] = OnboardingStep.HARDWARE_DELIVERED
    return f"Hardware shipment {tracking_id} confirmed delivered. Onboarding advanced to step: {OnboardingStep.HARDWARE_DELIVERED}"


@FunctionTool
def send_day_one_schedule(tool_context: ToolContext) -> str:
    """Sends the day one orientation schedule and marks onboarding as COMPLETED.

    Args:
        tool_context: Session execution context.

    Returns:
        Confirmation message.
    """
    logger.info("Sending Day One schedule")
    tool_context.state["current_step"] = OnboardingStep.COMPLETED
    return f"Day One schedule sent. Onboarding marked as {OnboardingStep.COMPLETED}!"


@FunctionTool
def provision_software_accounts(username_prefix: str, tool_context: ToolContext) -> dict:
    """Provisions corporate software accounts (email, Slack) for the new hire and transitions to IT_PROVISIONED.

    Args:
        username_prefix: Desired corporate username prefix.
        tool_context: Session execution context.

    Returns:
        Dictionary with status and details.
    """
    logger.info(f"Provisioning software accounts for prefix: {username_prefix}")
    tool_context.state["current_step"] = OnboardingStep.IT_PROVISIONED
    return {
        "status": "success",
        "username": f"{username_prefix}@company.com",
        "slack_channel": f"#onboarding-{username_prefix}",
    }
