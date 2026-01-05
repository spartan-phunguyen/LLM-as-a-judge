# LLM-as-a-Judge Brand Validation System

A Python implementation of the dual-flow brand-URL validation pipeline using multi-LLM judging (Claude, OpenAI, Gemini) to validate and recover brand URLs from search and crawled evidence.

## Architecture

This system implements the approach described in RFC-019 and RFC-020:

- **Flow A**: Search-anchored validation of claimed URLs (fast path)
- **Flow B**: Candidate discovery and recovery (when Flow A fails)
- **Multi-LLM Judging**: Weighted voting from Claude, OpenAI, and Gemini
- **Role-Specialized Prompting**: Each model focuses on different aspects
- **Veto Mechanism**: High-confidence negative signals can override positive votes

```
Test Cases → Flow A (Validate Claimed URL) → High Confidence → VALID
                                           → Low Confidence → Flow B (Discover Candidates) → RECOVERED or HUMAN_REVIEW
```

## Project Structure

```
LLM-as-a-judge/
├── src/
│   ├── config.py              # Configuration and API keys
│   ├── models/
│   │   └── schemas.py         # Pydantic data models
│   ├── evidence/
│   │   ├── normalizer.py      # Brand name normalization
│   │   ├── search.py          # Google Search via SerpAPI
│   │   └── crawler.py         # HTML crawling with BeautifulSoup
│   ├── judges/
│   │   ├── base_judge.py      # Base judge with rubric
│   │   ├── claude_judge.py    # Claude (content analysis)
│   │   ├── openai_judge.py    # OpenAI (entity matching)
│   │   ├── gemini_judge.py    # Gemini (web realism)
│   │   └── aggregator.py      # Vote aggregation and veto
│   ├── flows/
│   │   ├── flow_a.py          # Search-anchored validation
│   │   └── flow_b.py          # Candidate discovery
│   └── cli.py                 # CLI interface
├── tests/
│   └── test_cases.json        # Test cases
├── results/                    # Output directory
├── requirements.txt
├── .env                        # API keys (create from .env.example)
└── main.py                     # Entry point
```

## Setup

### 1. Set Up Virtual Environment (Recommended)

**Option A: Automated Setup (Easiest)**

```bash
# macOS/Linux
./setup_venv.sh

# Windows
setup_venv.bat
```

**Option B: Manual Setup**

```bash
# Create virtual environment
python3 -m venv venv

# Activate it
source venv/bin/activate  # macOS/Linux
# or
venv\Scripts\activate     # Windows

# Install dependencies
pip install --upgrade pip
pip install -r requirements.txt
```

💡 **Virtual environment recommended for dependency isolation**

### 2. Install Dependencies (Without Virtual Environment)

⚠️ **Not recommended** - use virtual environment instead

```bash
pip install -r requirements.txt
```

### 3. Configure API Keys

Create a `.env` file in the project root with your API keys:

```bash
# Copy the example file
cp .env.example .env

# Edit .env and add your API keys
OPENAI_API_KEY=your_openai_key_here
ANTHROPIC_API_KEY=your_anthropic_key_here
GOOGLE_API_KEY=your_google_key_here
SERPAPI_KEY=your_serpapi_key_here
```

Required API keys:
- **OpenAI**: Get from https://platform.openai.com/api-keys
- **Anthropic (Claude)**: Get from https://console.anthropic.com/
- **Google (Gemini)**: Get from https://aistudio.google.com/app/apikey
- **SerpAPI**: Get from https://serpapi.com/ (for Google search)

### 4. Create .env File

The `.env` file is gitignored. Create it manually with this content:

```env
# OpenAI API Key
OPENAI_API_KEY=your_openai_api_key_here

# Anthropic (Claude) API Key
ANTHROPIC_API_KEY=your_anthropic_api_key_here

# Google (Gemini) API Key
GOOGLE_API_KEY=your_google_api_key_here

# SerpAPI Key (for Google Search)
SERPAPI_KEY=your_serpapi_key_here

# Model Configuration
OPENAI_MODEL=gpt-4o
CLAUDE_MODEL=claude-3-5-sonnet-20241022
GEMINI_MODEL=gemini-1.5-flash

# Voting Weights (must sum to 1.0)
OPENAI_WEIGHT=0.4
CLAUDE_WEIGHT=0.35
GEMINI_WEIGHT=0.25

# Thresholds
FLOW_A_CONFIDENCE_THRESHOLD=0.75
FLOW_B_MIN_CONFIDENCE=0.70
VETO_CONFIDENCE_THRESHOLD=0.80

# Search and Crawl Settings
MAX_SEARCH_RESULTS=15
MAX_CANDIDATES_FLOW_B=7
CRAWL_TIMEOUT=10
USER_AGENT=BrandValidatorBot/1.0
```

## Usage

### Activate Virtual Environment (if using venv)

Before running the project, activate your virtual environment:

```bash
# macOS/Linux
source venv/bin/activate

# Windows
venv\Scripts\activate

# Quick activation (macOS/Linux)
./activate_venv.sh
```

### Run Validation on Test Cases

```bash
# Basic usage
python main.py tests/test_cases.json

# Specify output file
python main.py tests/test_cases.json -o results/my_results.json

# Run without progress bar
python main.py tests/test_cases.json --no-progress
```

### Test Cases

The system includes test cases from your provided list:

- **Valid Leads**: Power Crunch, ALOHA, Kate's Real Food, ONE Brands, Epic Provisions, Protein Puck
- **False Positives**: Quest Bar, Balance Bar, Mezcla, No Cow, Built Brands, IQBar, YES Bar, Thunderbird Bar, Jimmy! Bar
- **Missing from Database**: PowerBar, Bulletproof 360, Barebells

## How It Works

### Flow A: Search-Anchored Validation

1. **Normalize** brand name and generate aliases
2. **Search** Google for the brand
3. **Crawl** the claimed URL to extract evidence
4. **Judge** using all 3 LLM models with role-specific focus:
   - **OpenAI**: Entity matching, collision detection
   - **Claude**: Content depth, industry analysis
   - **Gemini**: Web realism, redirects, parked domains
5. **Aggregate** votes with weighted scoring
6. **Accept** if confidence ≥ 0.75, else trigger Flow B

### Flow B: Candidate Discovery & Recovery

1. **Extract** candidate URLs from search results
2. **Filter** invalid domains (Wikipedia, Amazon, etc.)
3. **Crawl** each candidate
4. **Judge** each candidate with all 3 models
5. **Rank** by aggregated confidence
6. **Select** winner if clear (confidence ≥ 0.70), else escalate to human review

### Multi-LLM Aggregation

- **Weighted Voting**: OpenAI (0.4), Claude (0.35), Gemini (0.25)
- **Veto Mechanism**: Any high-confidence negative on critical signals (brand_collision, wrong_industry, parked_domain, scam_likely) overrides positive votes
- **Signal Merging**: Combines signals detected by multiple judges
- **Confidence Calculation**: Based on weighted score, agreement rate, and variance penalty

## Output

Results are saved as JSON with detailed information:

```json
{
  "timestamp": "2025-12-31T10:00:00",
  "total_cases": 23,
  "results": [
    {
      "brand": "Power Crunch",
      "claimed_url": "https://powercrunch.com",
      "status": "VALID",
      "canonical_url": "https://www.powercrunch.com",
      "confidence": 0.94,
      "flow_used": "Flow A",
      "reasoning": "All models agree this is the official website",
      "signals": ["brand_match", "industry_match", "redirect_ok"],
      "repair_actions": ["redirect_followed"],
      "models_agree": 3,
      "average_confidence": 0.93,
      "veto_applied": false
    }
  ]
}
```

### Status Values

- **VALID**: High-confidence match via Flow A
- **RECOVERED**: URL corrected/discovered via Flow B
- **HUMAN_REVIEW**: Low confidence, needs manual verification
- **INVALID**: Veto applied (critical negative signals)

## Key Features

### 0. Smart Search Caching 💾

- **Automatic caching** of SerpAPI search results (enabled by default)
- **Saves costs**: Reduces API calls by ~90% on repeated runs
- **Fast**: Instant results for cached searches
- **Configurable**: 7-day expiry (adjustable)
- **Cache management**: View, clear, and manage cache with `cache_manager.py`

📖 **See [CACHE_GUIDE.md](CACHE_GUIDE.md) for caching documentation**

### 1. Role-Specialized Prompting (RFC-019 Heuristic #1)

Each LLM has a specialized focus:
- **OpenAI**: Brand name matching, collision detection
- **Claude**: Industry/category alignment, content depth
- **Gemini**: Redirect legitimacy, parked domain detection, social-only brands

### 2. Veto Mechanism (RFC-019 Heuristic #2)

Critical negative signals trigger immediate rejection:
- `wrong_industry`: Site is for different industry
- `brand_collision`: Different brand with similar name
- `parked_domain`: Domain parking or for-sale page
- `scam_likely`: Suspicious/fraudulent site

### 3. Repair Actions

Automatically detected and applied:
- `redirect_followed`: Legitimate redirect accepted
- `domain_update`: Corrected domain
- `parent_brand_detected`: Parent company site identified
- `social_only`: Social media-only brand

### 4. Evidence Extraction

Rich signals from crawling:
- Page title, meta description
- H1/H2 headings
- Schema.org markup
- Social media links
- Parent brand hints in footer
- Redirect chains

## Configuration

All settings are configurable via `.env`:

- **Model Selection**: Choose specific model versions
- **Voting Weights**: Adjust model influence (must sum to 1.0)
- **Confidence Thresholds**: Control Flow A→B trigger and minimum acceptance
- **Search/Crawl Limits**: Tune performance vs. thoroughness
- **Cache Settings**: Enable/disable caching, set expiry time

## Cost Estimation

Based on RFC-020 pricing (Dec 2025):

- **Flow A only** (80-90% of cases): $0.004 - $0.007 per lead
- **Flow B triggered** (10-20% of cases): $0.015 - $0.025 per lead
- **Average**: ~$0.006 per lead
- **SerpAPI cost**: ~$0.02 per search (cached after first run ✅)

For 100k leads/month: ~$600

**With caching enabled** (default): First run pays for searches, subsequent runs within 7 days use cache for free! 💰

## Cache Management

### View Cache

```bash
# List all cached searches
python cache_manager.py list

# Show cache statistics
python cache_manager.py stats
```

### Clear Cache

```bash
# Clear all cache
python cache_manager.py clear

# Clear cache older than 7 days
python cache_manager.py clear --older-than 7
```

### Disable Cache

In `.env`:
```env
ENABLE_SEARCH_CACHE=false
```

📖 **See [CACHE_GUIDE.md](CACHE_GUIDE.md) for complete caching documentation**

## Troubleshooting

### API Key Issues

```bash
⚠️  Missing API keys: OPENAI_API_KEY, ANTHROPIC_API_KEY
```

**Solution**: Create `.env` file with valid API keys

### Import Errors

```bash
ModuleNotFoundError: No module named 'openai'
```

**Solution**: Install dependencies: `pip install -r requirements.txt`

### SerpAPI Rate Limits

**Solution**: Consider upgrading SerpAPI plan or adding retry logic with exponential backoff

### Low Confidence Results

**Solution**: Check if:
- API keys are valid and have quota
- Brand name is correctly spelled
- Search results are returning relevant pages

## Development

### Adding New Judges

1. Create new judge class inheriting from `BaseJudge`
2. Implement `judge(evidence)` method
3. Add to `__init__.py` and update aggregator weights

### Customizing Rubric

Edit `BASE_RUBRIC` in `src/judges/base_judge.py` to adjust evaluation criteria.

### Adding Test Cases

Edit `tests/test_cases.json` to add new brands for validation.

## References

- **RFC-019**: LLM-as-a-Judge approach with escalation and heuristics
- **RFC-020**: Brand-URL enrichment and validation pipeline

## License

This project is for internal use and testing purposes.

