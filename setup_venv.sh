#!/bin/bash

# LLM-as-a-Judge Virtual Environment Setup Script
# This script automates the venv setup process

set -e  # Exit on error

echo "🚀 LLM-as-a-Judge Virtual Environment Setup"
echo "==========================================="
echo ""

# Check if Python is available
if ! command -v python3 &> /dev/null; then
    echo "❌ Error: python3 not found. Please install Python 3.8+ first."
    exit 1
fi

PYTHON_VERSION=$(python3 --version)
echo "✓ Found: $PYTHON_VERSION"
echo ""

# Step 1: Create virtual environment
echo "📦 Step 1: Creating virtual environment..."
if [ -d "venv" ]; then
    echo "⚠️  venv directory already exists. Remove it? (y/n)"
    read -r response
    if [ "$response" = "y" ]; then
        rm -rf venv
        echo "   Removed existing venv"
    else
        echo "   Keeping existing venv"
    fi
fi

if [ ! -d "venv" ]; then
    python3 -m venv venv
    echo "✓ Virtual environment created"
else
    echo "✓ Using existing virtual environment"
fi
echo ""

# Step 2: Activate virtual environment
echo "🔧 Step 2: Activating virtual environment..."
source venv/bin/activate
echo "✓ Virtual environment activated"
echo ""

# Step 3: Upgrade pip
echo "📥 Step 3: Upgrading pip..."
pip install --upgrade pip -q
PIP_VERSION=$(pip --version)
echo "✓ $PIP_VERSION"
echo ""

# Step 4: Install dependencies
echo "📚 Step 4: Installing dependencies..."
echo "   This may take a few minutes..."
pip install -r requirements.txt -q
echo "✓ All dependencies installed"
echo ""

# Step 5: Check for .env file
echo "🔑 Step 5: Checking configuration..."
if [ ! -f ".env" ]; then
    echo "⚠️  .env file not found"
    echo "   Copying .env.example to .env..."
    cp .env.example .env
    echo "✓ .env file created"
    echo ""
    echo "⚠️  IMPORTANT: Edit .env and add your API keys!"
    echo "   Required keys:"
    echo "   - OPENAI_API_KEY"
    echo "   - ANTHROPIC_API_KEY"
    echo "   - GOOGLE_API_KEY"
    echo "   - SERPAPI_KEY"
else
    echo "✓ .env file exists"
fi
echo ""

# Step 6: Verify installation
echo "✅ Step 6: Verifying installation..."
python -c "import openai; print('   ✓ openai')" 2>/dev/null || echo "   ⚠️  openai import failed"
python -c "import anthropic; print('   ✓ anthropic')" 2>/dev/null || echo "   ⚠️  anthropic import failed"
python -c "import google.generativeai; print('   ✓ google-generativeai')" 2>/dev/null || echo "   ⚠️  google-generativeai import failed"
python -c "import requests; print('   ✓ requests')" 2>/dev/null || echo "   ⚠️  requests import failed"
python -c "import bs4; print('   ✓ beautifulsoup4')" 2>/dev/null || echo "   ⚠️  beautifulsoup4 import failed"
python -c "from src.config import config; print('   ✓ project config')" 2>/dev/null || echo "   ⚠️  project config import failed"
echo ""

# Summary
echo "=========================================="
echo "✨ Setup Complete!"
echo "=========================================="
echo ""
echo "Next steps:"
echo "1. Edit .env and add your API keys:"
echo "   nano .env"
echo ""
echo "2. Activate the virtual environment (when starting work):"
echo "   source venv/bin/activate"
echo ""
echo "3. Run validation:"
echo "   python main.py tests/test_cases.json"
echo ""
echo "4. Deactivate when done:"
echo "   deactivate"
echo ""
echo "Enjoy! 🎉"
