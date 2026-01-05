# 🚀 Quick Start Guide

Get the LLM-as-a-Judge system running in 5 minutes!

## Prerequisites Check

```bash
# Check Python version (need 3.8+)
python3 --version

# Check pip
pip3 --version
```

If Python is not installed, get it from https://www.python.org/downloads/

---

## Step-by-Step Setup

### Step 1: Navigate to Project Directory

```bash
cd /Users/phunguyen/Desktop/LLM-as-a-judge
```

### Step 2: Set Up Virtual Environment

**Option A: Automated (Recommended)**

```bash
./setup_venv.sh
```

**Option B: Manual**

```bash
# Create virtual environment
python3 -m venv venv

# Activate it
source venv/bin/activate

# Install dependencies
pip install --upgrade pip
pip install -r requirements.txt
```

### Step 3: Configure API Keys

```bash
# Copy example file
cp .env.example .env

# Edit with your favorite editor
nano .env
# or
vim .env
# or
code .env  # VS Code
```

**Add your API keys:**

```env
OPENAI_API_KEY=sk-proj-your_key_here
ANTHROPIC_API_KEY=sk-ant-your_key_here
GOOGLE_API_KEY=AIzayour_key_here
SERPAPI_KEY=your_key_here
```

**Where to get API keys:**

| Service | URL | Free Tier |
|---------|-----|-----------|
| OpenAI | https://platform.openai.com/api-keys | $5 credit |
| Anthropic (Claude) | https://console.anthropic.com/ | $5 credit |
| Google (Gemini) | https://aistudio.google.com/app/apikey | Free |
| SerpAPI | https://serpapi.com/ | 100 searches/month |

### Step 4: Verify Installation

```bash
# Make sure venv is activated (you should see (venv) in prompt)
source venv/bin/activate

# Test imports
python -c "from src.config import config; print('✓ Config loaded')"
python -c "import openai; print('✓ OpenAI installed')"
python -c "import anthropic; print('✓ Anthropic installed')"
python -c "import google.generativeai; print('✓ Gemini installed')"
```

### Step 5: Run Your First Validation! 🎉

```bash
python main.py tests/test_cases.json
```

---

## What You'll See

### Initial Output

```
LLM-as-a-Judge Brand Validation System

Loaded 18 test cases from tests/test_cases.json

Processing: Power Crunch
  🔍 Flow A: Validating claimed URL for 'Power Crunch'...
    Found 15 search results
    💾 Cached 15 search results
    ✓ Crawled claimed URL successfully
    🤖 Consulting LLM judges...
      OpenAI: YES (confidence: 0.95)
      Claude: YES (confidence: 0.92)
      Gemini: YES (confidence: 0.91)
    📊 Result: VALID (confidence: 0.93)
```

### Results Table

```
┏━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━┳━━━━━━━━━━━━┳━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━┓
┃ Brand              ┃ Status     ┃ Confidence ┃ Flow   ┃ URL                ┃
┡━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━╇━━━━━━━━━━━━╇━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━┩
│ Power Crunch       │ ✓ VALID    │       0.93 │ Flow A │ powercrunch.com    │
│ ALOHA              │ ✓ VALID    │       0.91 │ Flow A │ aloha.com          │
│ Balance Bar        │ ✓ RECOVERED│       0.82 │ Flow B │ balance.com        │
└────────────────────┴────────────┴────────────┴────────┴────────────────────┘
```

### Summary Statistics

```
Summary:
  Total cases: 18
  Average confidence: 0.78

By Status:
  VALID: 10 (55.6%)
  RECOVERED: 5 (27.8%)
  HUMAN_REVIEW: 3 (16.7%)

By Flow:
  Flow A: 12 (66.7%)
  Flow B: 6 (33.3%)

Results saved to: results/validation_results_20251231_100000.json
```

---

## Common Issues & Solutions

### Issue 1: "SERPAPI_KEY not configured"

**Solution:**
```bash
# Check .env file exists
ls -la .env

# Check it has API keys
cat .env | grep SERPAPI_KEY

# If missing, edit .env and add:
SERPAPI_KEY=your_key_here
```

### Issue 2: "Module not found"

**Solution:**
```bash
# Make sure venv is activated
source venv/bin/activate

# Reinstall dependencies
pip install -r requirements.txt
```

### Issue 3: "Permission denied: main.py"

**Solution:**
```bash
chmod +x main.py
python main.py tests/test_cases.json
```

### Issue 4: API Rate Limits

**Solution:**
- SerpAPI free tier: 100 searches/month
- Use cache (enabled by default) for subsequent runs
- Upgrade your SerpAPI plan if needed

---

## Next Steps

### 1. Review Results

```bash
# View detailed JSON results
cat results/validation_results_*.json | python -m json.tool | less

# Or use jq if installed
cat results/validation_results_*.json | jq '.results[] | {brand, status, confidence}'
```

### 2. Manage Cache

```bash
# View cached searches
python cache_manager.py list

# See cache stats
python cache_manager.py stats

# Run again (uses cache, very fast!)
python main.py tests/test_cases.json
```

### 3. Add Your Own Test Cases

Edit `tests/test_cases.json`:

```json
{
  "categories": {
    "my_brands": {
      "description": "My custom brands",
      "cases": [
        {
          "brand": "Your Brand Name",
          "claimed_url": "https://yourbrand.com",
          "category": "food",
          "notes": "Custom test case"
        }
      ]
    }
  }
}
```

### 4. Customize Settings

Edit `.env` to adjust:

```env
# Model weights
OPENAI_WEIGHT=0.4
CLAUDE_WEIGHT=0.35
GEMINI_WEIGHT=0.25

# Confidence thresholds
FLOW_A_CONFIDENCE_THRESHOLD=0.75
FLOW_B_MIN_CONFIDENCE=0.70

# Cache settings
CACHE_EXPIRY_DAYS=7
```

---

## Daily Workflow

### Starting Work

```bash
cd /Users/phunguyen/Desktop/LLM-as-a-judge
source venv/bin/activate
```

### Running Validation

```bash
# Run on test cases
python main.py tests/test_cases.json

# Run with custom output
python main.py tests/test_cases.json -o results/my_results.json

# Run without progress bar (more detailed logs)
python main.py tests/test_cases.json --no-progress
```

### Finishing Work

```bash
deactivate
```

---

## Cost Tracking

### First Run
- SerpAPI: ~18 searches × $0.02 = ~$0.36
- LLM APIs: ~18 leads × $0.006 = ~$0.11
- **Total: ~$0.47**

### Subsequent Runs (with cache)
- SerpAPI: $0.00 (cached!)
- LLM APIs: ~$0.11
- **Total: ~$0.11** (77% savings!)

---

## Useful Commands

```bash
# Activate venv quickly
source venv/bin/activate

# Check what's installed
pip list

# View logs with timestamps
python main.py tests/test_cases.json 2>&1 | tee validation.log

# Count results by status
cat results/validation_*.json | jq '.results[].status' | sort | uniq -c

# Find high-confidence results
cat results/validation_*.json | jq '.results[] | select(.confidence > 0.9)'

# Clear old cache
python cache_manager.py clear --older-than 7

# Deactivate venv
deactivate
```

---

## Getting Help

- **Setup Issues**: See [SETUP_GUIDE.md](SETUP_GUIDE.md)
- **Virtual Environment**: See [VENV_SETUP.md](VENV_SETUP.md)
- **Caching**: See [CACHE_GUIDE.md](CACHE_GUIDE.md)
- **Full Documentation**: See [README.md](README.md)
- **Architecture**: See [docs/RFC-019.md](docs/RFC-019.md) and [docs/RFC-020.md](docs/RFC-020.md)

---

## Success Checklist

- [ ] Python 3.8+ installed
- [ ] Virtual environment created and activated
- [ ] Dependencies installed (`pip install -r requirements.txt`)
- [ ] `.env` file created with all 4 API keys
- [ ] Test run successful (`python main.py tests/test_cases.json`)
- [ ] Results file generated in `results/` directory
- [ ] Cache working (see `💾` symbols in output)

**All done? You're ready to validate brands! 🎊**

---

## Quick Reference Card

| Task | Command |
|------|---------|
| Activate venv | `source venv/bin/activate` |
| Run validation | `python main.py tests/test_cases.json` |
| View cache | `python cache_manager.py list` |
| Clear cache | `python cache_manager.py clear` |
| Check results | `cat results/validation_*.json` |
| Deactivate venv | `deactivate` |

Save this reference card for quick access! 📋

