#!/usr/bin/env python3
"""
Main entry point for LLM-as-a-Judge Brand Validation System

This script provides a simple interface to run brand validation
using the dual-flow (Flow A + Flow B) pipeline with multi-LLM judging.

Usage:
    python main.py tests/test_cases.json
    python main.py tests/test_cases.json -o results/my_results.json
    python main.py tests/test_cases.json --no-progress
"""

import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from src.cli import main

if __name__ == "__main__":
    main()


