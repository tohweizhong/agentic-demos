#!/usr/bin/env python3
"""
Test script for the Gemini Enterprise streamAssist API.
Runs the query: "List some issues in my jira"
"""

import sys
import os

# Ensure local imports work
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from run_streamassist import load_config, invoke_streamassist

def main():
    print("🧪 Running streamAssist Test Query...")
    config = load_config()
    query = "Do you see any Jira issues about identity?"
    
    # Run the query
    invoke_streamassist(query, config, verbose=True)
    print("\n✓ Test complete!")

if __name__ == "__main__":
    main()
