# Search Cache Guide

This system caches SerpAPI search results to save API calls and reduce costs.

## How It Works

- **What's Cached**: Search results (URLs, titles, snippets) from SerpAPI
- **What's NOT Cached**: HTML content (always fetched fresh with BeautifulSoup)
- **Storage**: Local JSON files in `.cache/search/` directory
- **Cache Key**: MD5 hash of the search query
- **Expiry**: 7 days by default (configurable)

## Benefits

1. **Cost Savings**: Avoid repeated SerpAPI calls for same brands
2. **Speed**: Instant results for cached searches
3. **Rate Limit Protection**: Reduces API usage
4. **Consistency**: Same search results across multiple runs

## Configuration

### Enable/Disable Cache

In `.env`:

```env
# Enable caching (default: true)
ENABLE_SEARCH_CACHE=true

# Cache expiry in days (default: 7)
CACHE_EXPIRY_DAYS=7
```

### Programmatic Control

```python
from src.evidence.search import SearchClient

# Use cache (default)
client = SearchClient()

# Disable cache for specific client
client = SearchClient(use_cache=False)
```

## Cache Management

### View Cache Contents

```bash
python cache_manager.py list
```

Output:
```
Query                          Results    Age (days)   Cached At           
--------------------------------------------------------------------------------
Power Crunch                   15         0            2025-12-31 10:00:00 
ALOHA                          15         1            2025-12-30 14:30:00 
Quest Bar                      15         2            2025-12-29 09:15:00 

Total: 3 entries
```

### View Cache Statistics

```bash
python cache_manager.py stats
```

Output:
```
Cache Statistics
----------------------------------------
Total entries: 3
Total size: 0.12 MB
Oldest entry: 2 days
Newest entry: 0 days
```

### Clear Cache

**Clear all cache:**
```bash
python cache_manager.py clear
```

**Clear old cache (e.g., older than 7 days):**
```bash
python cache_manager.py clear --older-than 7
```

## Cache Behavior

### First Search (Cache Miss)

```
Processing: Power Crunch
  🔍 Flow A: Validating claimed URL for 'Power Crunch'...
    Found 15 search results
    💾 Cached 15 search results
```

### Subsequent Search (Cache Hit)

```
Processing: Power Crunch
  🔍 Flow A: Validating claimed URL for 'Power Crunch'...
    💾 Loaded 15 results from cache (age: 0 days)
```

## Cache Invalidation

Cache entries are automatically invalidated:

1. **Age-based**: After `CACHE_EXPIRY_DAYS` (default: 7 days)
2. **Corruption**: If cache file is corrupted, it's deleted and regenerated
3. **Manual**: Use `cache_manager.py clear`

## File Structure

```
.cache/
└── search/
    ├── a3f8d9c2b1e4f5a6.json  # MD5 hash of "Power Crunch"
    ├── b7e2a1d8c9f3e4b5.json  # MD5 hash of "ALOHA"
    └── ...
```

### Cache File Format

```json
{
  "query": "Power Crunch",
  "cached_at": "2025-12-31T10:00:00.123456",
  "results": [
    {
      "position": 1,
      "title": "Power Crunch Official Website",
      "url": "https://powercrunch.com",
      "domain": "powercrunch.com",
      "snippet": "Power Crunch protein bars..."
    }
  ]
}
```

## Best Practices

### When to Clear Cache

Clear cache when:
- Brand has rebranded or changed domain
- Search results seem outdated
- Testing different scenarios
- Cache takes up too much space

### Cache Expiry Settings

Choose expiry based on your needs:

| Use Case | Recommended Expiry |
|----------|-------------------|
| Development/Testing | 1-3 days |
| Production (stable brands) | 7-14 days |
| Production (dynamic brands) | 3-7 days |
| One-time validation | 30+ days |

### Disable Cache When

Disable caching when:
- You need real-time search results
- Testing SerpAPI changes
- Brand recently launched/changed
- Debugging search issues

```env
ENABLE_SEARCH_CACHE=false
```

## Cost Analysis

### Without Cache

- 18 test cases × 1 search each = 18 SerpAPI calls
- Cost: ~$0.02 per search = ~$0.36 per run
- Running 10 times for testing = ~$3.60

### With Cache

- First run: 18 SerpAPI calls = ~$0.36
- Subsequent runs (within 7 days): 0 SerpAPI calls = $0.00
- Running 10 times for testing = ~$0.36 (97% savings!)

## Troubleshooting

### Cache Not Working

**Check if caching is enabled:**
```bash
grep ENABLE_SEARCH_CACHE .env
```

**Verify cache directory exists:**
```bash
ls -la .cache/search/
```

**Check logs for cache messages:**
Look for `💾 Loaded from cache` or `💾 Cached results` messages

### Stale Results

**Clear cache for specific brand:**
```bash
python cache_manager.py list
python cache_manager.py clear --older-than 0  # Clear all
```

**Reduce cache expiry:**
```env
CACHE_EXPIRY_DAYS=1
```

### Cache Corruption

If you see errors related to cache:

```bash
# Clear all cache
rm -rf .cache/search/
mkdir -p .cache/search/
```

The system will automatically regenerate cache as needed.

## Advanced Usage

### Programmatic Cache Access

```python
from src.evidence.search import SearchClient
from pathlib import Path
import json

# Create client
client = SearchClient()

# Check cache manually
cache_dir = Path(".cache/search")
for cache_file in cache_dir.glob("*.json"):
    with open(cache_file) as f:
        data = json.load(f)
        print(f"Query: {data['query']}")
        print(f"Results: {len(data['results'])}")
```

### Pre-populate Cache

For batch processing, pre-populate cache:

```python
from src.evidence.search import SearchClient

brands = ["Power Crunch", "ALOHA", "Quest Bar", ...]
client = SearchClient()

for brand in brands:
    results = client.search_brand(brand)
    print(f"Cached {len(results)} results for {brand}")
```

## Summary

- ✅ **Enabled by default** - no configuration needed
- 💰 **Saves money** - reduces SerpAPI calls by ~90%
- ⚡ **Faster** - instant results for cached searches
- 🔧 **Manageable** - easy to view, clear, and configure
- 🎯 **Smart** - only caches search URLs, not HTML content
- 📅 **Auto-expiring** - old cache entries are automatically removed

The cache is designed to be transparent and maintenance-free while providing significant cost and performance benefits!

