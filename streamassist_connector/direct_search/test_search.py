#!/usr/bin/env python3
"""
Test script for the direct Search API implementation.
Tests natural language queries and JQL translation.
"""

import os
import sys

# Ensure parent directory imports work
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from run_search import load_config, execute_search

def main():
    config = load_config()
    
    print("🧪 Running Direct Search API Test Suite...")
    print("=" * 60)
    
    # Test Case 1: Natural Language Question
    print("\n🟢 Test Case 1: Natural Language Question")
    query_1 = "Do you see any Jira issues about identity?"
    execute_search(query_1, config, verbose=True)
    
    # Test Case 2: Structured JQL Filter
    print("\n🟢 Test Case 2: Structured JQL Filter")
    query_2 = "project is not null"
    execute_search(query_2, config, verbose=True)

if __name__ == "__main__":
    main()
