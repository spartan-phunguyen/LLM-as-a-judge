"""Flow A: Search-anchored claimed URL validation"""

from typing import List, Callable
from concurrent.futures import ThreadPoolExecutor, as_completed

from ..models.schemas import Lead, Evidence, SearchResult, AggregatedResult, LLMVerdict
from ..evidence.normalizer import BrandNormalizer
from ..evidence.search import SearchClient
from ..evidence.crawler import WebCrawler
from ..judges.openai_judge import OpenAIJudge
from ..judges.claude_judge import ClaudeJudge
from ..judges.gemini_judge import GeminiJudge
from ..judges.aggregator import VoteAggregator
from ..config import config


def _judge_parallel(evidence: Evidence) -> List[LLMVerdict]:
    """
    Run all LLM judges in parallel for faster execution
    
    Args:
        evidence: Evidence bundle to judge
        
    Returns:
        List of verdicts from all judges
    """
    verdicts = []
    
    def call_openai():
        """Call OpenAI judge"""
        try:
            judge = OpenAIJudge()
            verdict = judge.judge(evidence)
            print(f"      OpenAI: {verdict.verdict} (confidence: {verdict.confidence:.2f})")
            return verdict
        except Exception as e:
            print(f"      ⚠️  OpenAI error: {str(e)}")
            return None
    
    def call_claude():
        """Call Claude judge"""
        try:
            judge = ClaudeJudge()
            verdict = judge.judge(evidence)
            print(f"      Claude: {verdict.verdict} (confidence: {verdict.confidence:.2f})")
            return verdict
        except Exception as e:
            print(f"      ⚠️  Claude error: {str(e)}")
            return None
    
    def call_gemini():
        """Call Gemini judge"""
        try:
            judge = GeminiJudge()
            verdict = judge.judge(evidence)
            print(f"      Gemini: {verdict.verdict} (confidence: {verdict.confidence:.2f})")
            return verdict
        except Exception as e:
            print(f"      ⚠️  Gemini error: {str(e)}")
            return None
    
    # Execute all judges in parallel
    with ThreadPoolExecutor(max_workers=3) as executor:
        futures = {
            executor.submit(call_openai): "OpenAI",
            executor.submit(call_claude): "Claude",
            executor.submit(call_gemini): "Gemini"
        }
        
        for future in as_completed(futures):
            verdict = future.result()
            if verdict is not None:
                verdicts.append(verdict)
    
    return verdicts


def flow_a_validation(lead: Lead) -> AggregatedResult:
    """
    Flow A: Validate claimed URL using search-anchored evidence
    
    This is the fast path that validates the claimed URL against search results
    and crawled evidence. If confidence is high, accepts the URL. Otherwise,
    triggers Flow B for recovery.
    
    Args:
        lead: Lead with brand and claimed URL
        
    Returns:
        Aggregated validation result
    """
    print(f"  🔍 Flow A: Validating claimed URL for '{lead.brand}'...")
    
    # Step 1: Normalize brand
    normalizer = BrandNormalizer()
    canonical_brand = normalizer.normalize(lead.brand)
    aliases = normalizer.generate_aliases(lead.brand)
    category_hint = lead.category or normalizer.infer_category(lead.brand)
    
    # Step 2: Search Google for brand
    try:
        search_client = SearchClient()
        search_results = search_client.search_brand_with_category(
            lead.brand,
            category_hint,
            max_results=config.MAX_SEARCH_RESULTS
        )
        print(f"    Found {len(search_results)} search results")
    except Exception as e:
        print(f"    ⚠️  Search failed: {str(e)}")
        search_results = []
    
    # Step 3: Crawl claimed URL (if provided)
    crawled_data = None
    if lead.claimed_url:
        try:
            crawler = WebCrawler()
            crawled_data = crawler.crawl(lead.claimed_url)
            
            if crawled_data.evidence_quality == "high":
                print(f"    ✓ Crawled claimed URL successfully")
            else:
                print(f"    ⚠️  Crawl issue: {crawled_data.error}")
        except Exception as e:
            print(f"    ⚠️  Crawl failed: {str(e)}")
    
    # Step 4: Build evidence bundle
    evidence = Evidence(
        brand=canonical_brand,
        aliases=aliases,
        category_hint=category_hint,
        claimed_url=lead.claimed_url,
        search_results=search_results,
        crawled_data=crawled_data
    )
    
    # Step 5: Multi-LLM judgment (using configured mode)
    from ..judges.judge_factory import get_judges_and_execute
    verdicts = get_judges_and_execute(evidence)
    
    # Step 6: Aggregate votes
    aggregator = VoteAggregator()
    result = aggregator.aggregate(
        verdicts=verdicts,
        brand=lead.brand,
        claimed_url=lead.claimed_url,
        canonical_url=lead.claimed_url,
        flow_used="Flow A",
        evidence=evidence  # Pass evidence for meta-judge
    )
    
    print(f"    📊 Result: {result.status.value} (confidence: {result.confidence:.2f})")
    
    # Store search results for potential Flow B use
    result._search_results = search_results  # Private attribute for Flow B
    
    return result


