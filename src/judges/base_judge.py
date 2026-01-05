"""Base judge interface and shared prompt templates"""

from abc import ABC, abstractmethod
from typing import Optional
import time
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from ..models.schemas import Evidence, LLMVerdict
from ..config import config


class BaseJudge(ABC):
    """Abstract base class for LLM judges"""
    
    # Shared rubric from RFC-019
    BASE_RUBRIC = """
You are an expert brand validation judge. Your task is to determine if a given URL is the official website for a brand.

RUBRIC FOR EVALUATION:
1. Brand Name Match (Critical): Does the site clearly represent the claimed brand?
2. Industry/Category Alignment: Does the site's content match the expected category (e.g., food, beverage)?
3. Domain Legitimacy: Is this a legitimate, non-parked, non-placeholder domain?
4. Redirect Handling: Legitimate redirects to official domains are VALID (e.g., brandname.com → www.brandname.com)
5. Parent Brand: If site is for parent company but clearly shows the brand, it's VALID
6. Social-Only Brands: Active, official social media profiles are valid if no website exists

CRITICAL NEGATIVE SIGNALS (Immediate NO if detected):
- wrong_industry: Site is clearly for a different industry (e.g., fashion brand when expecting food)
- brand_collision: Site is for a completely different brand with similar name (e.g., Jimmy Choo vs Jimmy Bar)
- parked_domain: Domain parking page or "for sale" page
- scam_likely: Suspicious or fraudulent site

POSITIVE SIGNALS:
- brand_match: Brand name appears prominently on site
- industry_match: Content matches expected category
- redirect_ok: Legitimate redirect to official site
- parent_brand: Parent company site that represents the brand
- social_only: Official social media presence (for brands without websites)
- footer_match: Footer contains brand information
- schema_present: Schema.org markup for Organization/Product

OUTPUT FORMAT (CRITICAL - MUST FOLLOW EXACTLY):
Respond with ONLY valid JSON. Do NOT include any text before or after the JSON object.

Required JSON structure:
{
  "verdict": "YES" | "NO" | "UNCERTAIN",
  "confidence": 0.95,
  "reasoning": "Brief explanation of your decision",
  "signals": ["list", "of", "detected", "signals"],
  "critical_negative": null
}

Field requirements:
- verdict: MUST be exactly "YES", "NO", or "UNCERTAIN" (string)
- confidence: MUST be a number between 0.0 and 1.0 (float)
- reasoning: MUST be a string explaining the decision
- signals: MUST be an array of strings (can be empty [])
- critical_negative: MUST be a string or null

GUIDELINES:
- Be strict on brand_collision and wrong_industry
- Accept legitimate redirects
- Accept parent brand sites if they clearly represent the brand
- If uncertain (low evidence quality, ambiguous), return UNCERTAIN with confidence < 0.7
"""
    
    def __init__(self, model_name: str):
        """
        Initialize judge
        
        Args:
            model_name: Name/identifier for this judge's model
        """
        self.model_name = model_name
    
    @abstractmethod
    def judge(self, evidence: Evidence, role_focus: Optional[str] = None) -> LLMVerdict:
        """
        Judge the evidence and return a verdict
        
        Args:
            evidence: Evidence bundle to evaluate
            role_focus: Optional role-specific focus instructions
            
        Returns:
            LLM verdict with confidence and reasoning
        """
        pass
    
    def _format_evidence_for_prompt(self, evidence: Evidence) -> str:
        """
        Format evidence bundle into a readable prompt section
        
        Args:
            evidence: Evidence bundle
            
        Returns:
            Formatted evidence string
        """
        parts = []
        
        # Brand information
        parts.append(f"BRAND: {evidence.brand}")
        if evidence.aliases:
            parts.append(f"ALIASES: {', '.join(evidence.aliases)}")
        if evidence.category_hint:
            parts.append(f"EXPECTED CATEGORY: {evidence.category_hint}")
        
        # Claimed URL
        if evidence.claimed_url:
            parts.append(f"\nCLAIMED URL: {evidence.claimed_url}")
        
        # Search results
        if evidence.search_results:
            parts.append(f"\nTOP SEARCH RESULTS:")
            for result in evidence.search_results[:5]:  # Top 5
                parts.append(f"  #{result.position}: {result.title}")
                parts.append(f"    URL: {result.url}")
                parts.append(f"    Domain: {result.domain}")
                if result.snippet:
                    parts.append(f"    Snippet: {result.snippet[:150]}...")
        
        # Crawled data
        if evidence.crawled_data and evidence.crawled_data.evidence_quality != "low":
            crawled = evidence.crawled_data
            parts.append(f"\nCRAWLED PAGE EVIDENCE:")
            parts.append(f"  Final URL: {crawled.url}")
            
            if crawled.redirect_chain:
                parts.append(f"  Redirects: {' → '.join(crawled.redirect_chain)} → {crawled.url}")
            
            if crawled.title:
                parts.append(f"  Title: {crawled.title}")
            
            if crawled.meta_description:
                parts.append(f"  Description: {crawled.meta_description[:200]}...")
            
            if crawled.headings:
                parts.append(f"  Headings: {', '.join(crawled.headings[:5])}")
            
            if crawled.schema_types:
                parts.append(f"  Schema Types: {', '.join(crawled.schema_types)}")
            
            if crawled.social_links:
                parts.append(f"  Social Links: {len(crawled.social_links)} found")
            
            if crawled.parent_brand_hint:
                parts.append(f"  ⚠️  Parent brand relationship detected in footer")
        
        elif evidence.crawled_data and evidence.crawled_data.error:
            parts.append(f"\nCRAWLED PAGE EVIDENCE:")
            parts.append(f"  ❌ Error: {evidence.crawled_data.error}")
        
        return "\n".join(parts)
    
    def _parse_json_response(self, response_text: str) -> dict:
        """
        Parse JSON response, handling markdown code blocks and errors
        
        Args:
            response_text: Raw response text
            
        Returns:
            Parsed JSON dict
        """
        import json
        import re
        
        # Try to extract JSON from markdown code blocks
        json_match = re.search(r'```(?:json)?\s*(\{.*?\})\s*```', response_text, re.DOTALL)
        if json_match:
            response_text = json_match.group(1)
        
        # Remove any leading/trailing text that's not JSON
        response_text = response_text.strip()
        if not response_text.startswith('{'):
            # Try to find the first {
            start = response_text.find('{')
            if start >= 0:
                end = response_text.rfind('}')
                if end >= 0:
                    response_text = response_text[start:end+1]
                else:
                    response_text = response_text[start:]
        
        try:
            return json.loads(response_text)
        except json.JSONDecodeError as e:
            # If JSON parsing fails, try to fix common issues
            # Fix unterminated strings by finding the last complete brace
            if '{' in response_text:
                # Try to find valid JSON by progressively trimming from the end
                for i in range(len(response_text), 0, -1):
                    try:
                        return json.loads(response_text[:i])
                    except:
                        continue
            
            # If all else fails, return a default uncertain verdict
            print(f"      ⚠️  JSON parsing failed: {str(e)}, returning default")
            return {
                "verdict": "UNCERTAIN",
                "confidence": 0.0,
                "reasoning": f"Failed to parse response: {str(e)}",
                "signals": [],
                "critical_negative": None
            }


