#!/bin/bash

# Exit on error
set -e

# 1. Ensure environment variables are set
if [ -f "./set_vars.sh" ]; then
    echo "Sourcing environment variables from set_vars.sh..."
    # Sourcing will set variables for this script's process
    source ./set_vars.sh
fi

# 2. Verify required variables
if [ -z "$GOOGLE_CLOUD_PROJECT" ]; then
    echo "Error: GOOGLE_CLOUD_PROJECT environment variable is not set."
    echo "Please set it in set_vars.sh or run: export GOOGLE_CLOUD_PROJECT='your-project-id'"
    exit 1
fi

# Set default region to us-central1 if not specified in environment
REGION=${GOOGLE_CLOUD_LOCATION:-"us-central1"}

echo "Deploying agent to Agent Engine..."
echo "  Project: $GOOGLE_CLOUD_PROJECT"
echo "  Region: $REGION"

# 3. Determine the adk command path
if [ -f "./wz.venv/bin/adk" ]; then
    ADK_CMD="./wz.venv/bin/adk"
    echo "Using adk from wz.venv..."
else
    ADK_CMD="adk"
    echo "Using system adk..."
fi

# 4. Run the deployment command
$ADK_CMD deploy agent_engine \
    --project "$GOOGLE_CLOUD_PROJECT" \
    --region "$REGION" \
    --display_name "my_agent" \
    my_agent

echo "Deployment completed!"
