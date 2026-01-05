#!/bin/bash

# Quick activation script for the virtual environment

if [ ! -d "venv" ]; then
    echo "❌ Virtual environment not found!"
    echo "Run ./setup_venv.sh first to create it."
    exit 1
fi

echo "🔧 Activating LLM-as-a-Judge virtual environment..."
source venv/bin/activate
echo "✓ Virtual environment activated"
echo ""
echo "You can now run:"
echo "  python main.py tests/test_cases.json"
echo ""
echo "To deactivate when done, run:"
echo "  deactivate"
