"""Flow B: Brand-based discovery and URL recovery"""

from typing import List, Dict
from urllib.parse import urlparse
from concurrent.futures import ThreadPoolExecutor, as_completed

from ..models.schemas import Lead, Evidence, SearchResult, CrawledEvidence, AggregatedResult, LLMVerdict
from ..evidence.normalizer import BrandNormalizer
from ..evidence.search import SearchClient
from ..evidence.crawler import WebCrawler
from ..judges.openai_judge import OpenAIJudge
from ..judges.claude_judge import ClaudeJudge
from ..judges.gemini_judge import GeminiJudge
from ..judges.aggregator import VoteAggregator
from ..config import config


def _judge_candidate_parallel(evidence: Evidence) -> List[LLMVerdict]:
    """
    Run all LLM judges in parallel for a candidate
    
    Args:
        evidence: Evidence bundle for candidate
        
    Returns:
        List of verdicts from all judges
    """
    verdicts = []
    
    def call_openai():
        """Call OpenAI judge"""
        try:
            judge = OpenAIJudge()
            return judge.judge(evidence)
        except Exception as e:
            print(f"      ⚠️  OpenAI error: {str(e)}")
            return None
    
    def call_claude():
        """Call Claude judge"""
        try:
            judge = ClaudeJudge()
            return judge.judge(evidence)
        except Exception as e:
            print(f"      ⚠️  Claude error: {str(e)}")
            return None
    
    def call_gemini():
        """Call Gemini judge"""
        try:
            judge = GeminiJudge()
            return judge.judge(evidence)
        except Exception as e:
            print(f"      ⚠️  Gemini error: {str(e)}")
            return None
    
    # Execute all judges in parallel
    with ThreadPoolExecutor(max_workers=3) as executor:
        futures = [
            executor.submit(call_openai),
            executor.submit(call_claude),
            executor.submit(call_gemini)
        ]
        
        for future in as_completed(futures):
            verdict = future.result()
            if verdict is not None:
                verdicts.append(verdict)
    
    return verdicts


def flow_b_recovery(lead: Lead, search_results: List[SearchResult] = None) -> AggregatedResult:
    """
    Flow B: Discover and rank candidate URLs when Flow A fails
    
    This recovery flow discovers candidate URLs from search results, crawls each,
    and uses multi-LLM voting to select the best match. If no clear winner emerges,
    escalates to human review.
    
    Args:
        lead: Lead with brand information
        search_results: Optional search results from Flow A (to avoid re-searching)
        
    Returns:
        Aggregated validation result
    """
    print(f"  🔄 Flow B: Attempting recovery for '{lead.brand}'...")
    
    # Step 1: Normalize brand
    normalizer = BrandNormalizer()
    canonical_brand = normalizer.normalize(lead.brand)
    aliases = normalizer.generate_aliases(lead.brand)
    category_hint = lead.category or normalizer.infer_category(lead.brand)
    
    # Step 2: Get search results (use provided or search again)
    if not search_results:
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
    
    # Step 3: Extract and filter candidate URLs
    candidates = _extract_candidates(search_results, lead.claimed_url)
    print(f"    Found {len(candidates)} candidate URLs")
    
    if not candidates:
        return _create_no_candidates_result(lead, canonical_brand)
    
    # Step 4: Crawl all candidates
    crawler = WebCrawler()
    candidate_crawls = []
    
    for candidate_url in candidates:
        try:
            crawled = crawler.crawl(candidate_url)
            candidate_crawls.append(crawled)
            
            if crawled.evidence_quality == "high":
                print(f"    ✓ Crawled: {crawled.url}")
            else:
                print(f"    ⚠️  Low quality: {candidate_url}")
        except Exception as e:
            print(f"    ⚠️  Failed to crawl {candidate_url}: {str(e)}")
    
    # Filter out low quality crawls
    candidate_crawls = [c for c in candidate_crawls if c.evidence_quality == "high"]
    
    if not candidate_crawls:
        return _create_no_candidates_result(lead, canonical_brand)
    
    # Step 5: Judge each candidate (parallel judging per candidate)
    print(f"    🤖 Judging {len(candidate_crawls)} candidates in parallel...")
    
    candidate_results = []
    
    for crawled in candidate_crawls:
        # Build evidence for this candidate
        evidence = Evidence(
            brand=canonical_brand,
            aliases=aliases,
            category_hint=category_hint,
            claimed_url=crawled.url,
            search_results=search_results,
            crawled_data=crawled
        )
        
        # Get verdicts from all judges (using configured mode)
        from ..judges.judge_factory import get_judges_and_execute
        verdicts = get_judges_and_execute(evidence)
        
        if verdicts:
            # Aggregate for this candidate
            aggregator = VoteAggregator()
            result = aggregator.aggregate(
                verdicts=verdicts,
                brand=lead.brand,
                claimed_url=lead.claimed_url,
                canonical_url=crawled.url,
                flow_used="Flow B",
                evidence=evidence  # Pass evidence for meta-judge
            )
            
            candidate_results.append({
                "url": crawled.url,
                "result": result,
                "confidence": result.confidence
            })
            
            print(f"      {crawled.url}: {result.status.value} ({result.confidence:.2f})")
    
    # Step 6: Select winner
    if not candidate_results:
        return _create_no_candidates_result(lead, canonical_brand)
    
    # Sort by confidence
    candidate_results.sort(key=lambda x: x["confidence"], reverse=True)
    
    best_candidate = candidate_results[0]
    
    # Check if we have a clear winner
    if best_candidate["confidence"] >= config.FLOW_B_MIN_CONFIDENCE:
        print(f"    ✓ Winner: {best_candidate['url']} (confidence: {best_candidate['confidence']:.2f})")
        return best_candidate["result"]
    
    # Check if second best is very close (ambiguous)
    if len(candidate_results) > 1:
        second_best = candidate_results[1]
        if best_candidate["confidence"] - second_best["confidence"] < 0.1:
            print(f"    ⚠️  Ambiguous: Top candidates too close")
            return _create_ambiguous_result(lead, canonical_brand, candidate_results)
    
    # Low confidence winner
    print(f"    ⚠️  Low confidence winner, escalating to human review")
    return best_candidate["result"]


def _extract_candidates(search_results: List[SearchResult], claimed_url: str = None) -> List[str]:
    """
    Extract and filter candidate URLs from search results
    
    Args:
        search_results: Search results to extract from
        claimed_url: Original claimed URL (to exclude if already tested)
        
    Returns:
        List of candidate URLs
    """
    candidates = []
    seen_domains = set()
    
    # Normalize claimed domain for comparison
    claimed_domain = None
    if claimed_url:
        claimed_domain = BrandNormalizer.extract_domain_from_url(claimed_url)
    
    for result in search_results[:config.MAX_CANDIDATES_FLOW_B]:
        url = result.url
        domain = result.domain
        
        # Skip if already seen this domain
        if domain in seen_domains:
            continue
        
        # Skip if this is the claimed URL (already tested in Flow A)
        if claimed_domain and domain == claimed_domain:
            continue
        
        # Filter out obvious non-candidates
        if _is_invalid_domain(domain):
            continue
        
        candidates.append(url)
        seen_domains.add(domain)
    
    return candidates


def _is_invalid_domain(domain: str) -> bool:
    """Check if domain should be filtered out"""
    # Filter out common non-brand domains
    invalid_patterns = [
        'wikipedia.org',
        'facebook.com',
        'instagram.com',
        'twitter.com',
        'linkedin.com',
        'youtube.com',
        'amazon.com',
        'walmart.com',
        'target.com',
        'ebay.com',
        'yelp.com',
        'maps.google.com',
    ]
    
    domain_lower = domain.lower()
    
    for pattern in invalid_patterns:
        if pattern in domain_lower:
            return True
    
    return False


def _create_no_candidates_result(lead: Lead, canonical_brand: str) -> AggregatedResult:
    """Create result when no valid candidates found"""
    from ..models.schemas import ValidationStatus
    
    return AggregatedResult(
        brand=lead.brand,
        claimed_url=lead.claimed_url,
        status=ValidationStatus.HUMAN_REVIEW,
        canonical_url=None,
        confidence=0.0,
        reasoning="No valid candidate URLs found in search results",
        signals=[],
        repair_actions=[],
        llm_votes=[],
        models_agree=0,
        average_confidence=0.0,
        flow_used="Flow B"
    )


def _create_ambiguous_result(
    lead: Lead,
    canonical_brand: str,
    candidate_results: List[Dict]
) -> AggregatedResult:
    """Create result when top candidates are too close to decide"""
    from ..models.schemas import ValidationStatus
    
    # Merge votes from top 2 candidates
    all_verdicts = []
    if candidate_results:
        for candidate in candidate_results[:2]:
            all_verdicts.extend(candidate["result"].llm_votes)
    
    return AggregatedResult(
        brand=lead.brand,
        claimed_url=lead.claimed_url,
        status=ValidationStatus.HUMAN_REVIEW,
        canonical_url=None,
        confidence=candidate_results[0]["confidence"] if candidate_results else 0.0,
        reasoning=f"Ambiguous results: Multiple candidates with similar confidence",
        signals=[],
        repair_actions=[],
        llm_votes=all_verdicts,
        models_agree=0,
        average_confidence=candidate_results[0]["confidence"] if candidate_results else 0.0,
        flow_used="Flow B"
    )


