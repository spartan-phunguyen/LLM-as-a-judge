"""Pydantic models for data validation and serialization"""

from typing import Optional, List, Dict, Any
from enum import Enum
from pydantic import BaseModel, Field, HttpUrl


class ValidationStatus(str, Enum):
    """Validation status outcomes"""
    VALID = "VALID"
    RECOVERED = "RECOVERED"
    UNCERTAIN = "UNCERTAIN"
    INVALID = "INVALID"
    HUMAN_REVIEW = "HUMAN_REVIEW"


class RepairAction(str, Enum):
    """Types of repair actions applied"""
    DOMAIN_UPDATE = "domain_update"
    ADD_ALIAS = "add_alias"
    PARENT_BRAND_DETECTED = "parent_brand_detected"
    REDIRECT_FOLLOWED = "redirect_followed"
    SOCIAL_ONLY = "social_only"


class Lead(BaseModel):
    """Input lead with brand and claimed URL"""
    brand: str = Field(..., description="Brand name")
    claimed_url: Optional[str] = Field(None, description="Claimed URL from data source")
    category: Optional[str] = Field(None, description="Product category hint")
    notes: Optional[str] = Field(None, description="Additional notes or context")
    issue: Optional[str] = Field(None, description="Known issue with this lead")
    
    class Config:
        json_schema_extra = {
            "example": {
                "brand": "Quest Bar",
                "claimed_url": "https://questnutrition.com",
                "category": "food",
                "notes": "Valid lead"
            }
        }


class SearchResult(BaseModel):
    """Single search result from SERP"""
    position: int = Field(..., description="Position in search results")
    title: str = Field(..., description="Page title")
    url: str = Field(..., description="Result URL")
    domain: str = Field(..., description="Extracted domain")
    snippet: Optional[str] = Field(None, description="Search result snippet")
    
    class Config:
        json_schema_extra = {
            "example": {
                "position": 1,
                "title": "Quest Nutrition | Protein Bars & Snacks",
                "url": "https://www.questnutrition.com",
                "domain": "questnutrition.com",
                "snippet": "Quest Nutrition makes delicious protein bars..."
            }
        }


class CrawledEvidence(BaseModel):
    """Evidence extracted from HTML crawling"""
    url: str = Field(..., description="Final URL after redirects")
    original_url: str = Field(..., description="Original URL requested")
    status_code: Optional[int] = Field(None, description="HTTP status code")
    title: Optional[str] = Field(None, description="Page title")
    meta_description: Optional[str] = Field(None, description="Meta description")
    headings: List[str] = Field(default_factory=list, description="H1/H2 headings")
    social_links: List[str] = Field(default_factory=list, description="Social media links found")
    schema_types: List[str] = Field(default_factory=list, description="Schema.org types found")
    parent_brand_hint: bool = Field(False, description="Footer mentions parent/subsidiary")
    redirect_chain: List[str] = Field(default_factory=list, description="Redirect chain followed")
    evidence_quality: str = Field("unknown", description="Quality of extracted evidence")
    error: Optional[str] = Field(None, description="Error message if crawl failed")
    html_content: Optional[str] = Field(None, description="Raw HTML content (truncated to 10KB)")
    
    class Config:
        json_schema_extra = {
            "example": {
                "url": "https://www.questnutrition.com",
                "original_url": "https://questnutrition.com",
                "status_code": 200,
                "title": "Quest Nutrition - Protein Bars",
                "meta_description": "Quest makes delicious protein bars...",
                "headings": ["Quest Nutrition", "Our Products"],
                "social_links": ["https://instagram.com/questnutrition"],
                "schema_types": ["Organization", "Product"],
                "parent_brand_hint": False,
                "redirect_chain": [],
                "evidence_quality": "high"
            }
        }


class Evidence(BaseModel):
    """Complete evidence bundle for LLM judgment"""
    brand: str = Field(..., description="Canonical brand name")
    aliases: List[str] = Field(default_factory=list, description="Brand name aliases")
    category_hint: Optional[str] = Field(None, description="Inferred category")
    claimed_url: Optional[str] = Field(None, description="Original claimed URL")
    search_results: List[SearchResult] = Field(default_factory=list, description="Top search results")
    crawled_data: Optional[CrawledEvidence] = Field(None, description="Crawled evidence for claimed URL")
    candidate_crawls: List[CrawledEvidence] = Field(default_factory=list, description="Crawled candidates for Flow B")
    
    class Config:
        json_schema_extra = {
            "example": {
                "brand": "quest bar",
                "aliases": ["Quest", "Quest Nutrition"],
                "category_hint": "food",
                "claimed_url": "https://questnutrition.com",
                "search_results": [],
                "crawled_data": None
            }
        }


class VerdictResponse(BaseModel):
    """Structured output schema for LLM judge responses"""
    verdict: str = Field(..., description="Must be exactly 'YES', 'NO', or 'UNCERTAIN'")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Confidence score between 0.0 and 1.0")
    reasoning: str = Field(..., description="Explanation for the verdict")
    signals: List[str] = Field(default_factory=list, description="List of detected signals")
    critical_negative: Optional[str] = Field(None, description="Critical negative signal for veto (null if none)")


class LLMVerdict(BaseModel):
    """Verdict from a single LLM judge"""
    model: str = Field(..., description="LLM model name")
    verdict: str = Field(..., description="YES, NO, or UNCERTAIN")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Confidence score")
    reasoning: str = Field(..., description="Explanation for the verdict")
    signals: List[str] = Field(default_factory=list, description="Detected signals")
    critical_negative: Optional[str] = Field(None, description="Critical negative signal for veto")
    
    class Config:
        json_schema_extra = {
            "example": {
                "model": "gpt-4o",
                "verdict": "YES",
                "confidence": 0.92,
                "reasoning": "Brand name matches, domain is official, industry aligns with food manufacturing",
                "signals": ["brand_match", "industry_match", "official_domain"],
                "critical_negative": None
            }
        }


class AggregatedResult(BaseModel):
    """Final aggregated result from multi-LLM voting"""
    lead_id: Optional[str] = Field(None, description="Lead identifier")
    brand: str = Field(..., description="Brand name")
    claimed_url: Optional[str] = Field(None, description="Original claimed URL")
    status: ValidationStatus = Field(..., description="Final validation status")
    canonical_url: Optional[str] = Field(None, description="Determined canonical URL")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Aggregated confidence")
    reasoning: str = Field(..., description="Aggregated reasoning")
    signals: List[str] = Field(default_factory=list, description="Combined signals")
    repair_actions: List[RepairAction] = Field(default_factory=list, description="Applied repair actions")
    llm_votes: List[LLMVerdict] = Field(default_factory=list, description="Individual LLM verdicts")
    models_agree: int = Field(..., description="Number of models in agreement")
    average_confidence: float = Field(..., ge=0.0, le=1.0, description="Average confidence across models")
    flow_used: str = Field(..., description="Flow A or Flow B")
    veto_applied: bool = Field(False, description="Whether veto mechanism was triggered")
    veto_reason: Optional[str] = Field(None, description="Reason for veto if applied")
    
    class Config:
        json_schema_extra = {
            "example": {
                "lead_id": "12345",
                "brand": "Quest Bar",
                "claimed_url": "https://questnutrition.com",
                "status": "VALID",
                "canonical_url": "https://www.questnutrition.com",
                "confidence": 0.92,
                "reasoning": "All models agree this is the official website",
                "signals": ["brand_match", "industry_match", "redirect_ok"],
                "repair_actions": ["REDIRECT_FOLLOWED"],
                "llm_votes": [],
                "models_agree": 3,
                "average_confidence": 0.91,
                "flow_used": "Flow A",
                "veto_applied": False
            }
        }


