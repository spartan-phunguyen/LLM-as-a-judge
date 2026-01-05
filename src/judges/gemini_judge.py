"""Google Gemini judge implementation"""

import json
import time
from typing import Optional
import google.generativeai as genai
from google.api_core import exceptions as google_exceptions
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from ..config import config
from ..models.schemas import Evidence, LLMVerdict, VerdictResponse
from .base_judge import BaseJudge


class GeminiJudge(BaseJudge):
    """Gemini-based judge with focus on web realism and technical signals"""
    
    # Role-specific focus for Gemini
    ROLE_FOCUS = """
SPECIAL FOCUS FOR YOUR ROLE:
- Web realism signals: Analyze redirects, domain quality, technical indicators
- Parked/placeholder detection: Identify domains that are parked, for sale, or placeholders
- Redirect legitimacy: Determine if redirects are legitimate (e.g., brand.com → www.brand.com) or suspicious
- Social-only brands: Recognize when brands operate primarily through social media (Instagram, Facebook)
- Domain quality: Assess if domain appears professional and actively maintained
- Check for common parked domain indicators: "This domain is for sale", generic templates, advertising-heavy pages
"""
    
    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        """
        Initialize Gemini judge
        
        Args:
            api_key: Google API key (defaults to config)
            model: Model name (defaults to config)
        """
        super().__init__("Gemini-1.5-Flash")
        self.api_key = api_key or config.GOOGLE_API_KEY
        self.model_name_api = model or config.GEMINI_MODEL
        
        if not self.api_key:
            raise ValueError("GOOGLE_API_KEY not configured")
        
        # Configure Gemini
        genai.configure(api_key=self.api_key)
        
        # Get JSON schema from Pydantic model
        self.response_schema = VerdictResponse.model_json_schema()
        
        self.model = genai.GenerativeModel(
            model_name=self.model_name_api,
            generation_config={
                "temperature": 0.3,
                "max_output_tokens": 1000,
                "response_mime_type": "application/json",
                "response_schema": self.response_schema
            },
            system_instruction="You are a brand validation expert. Respond with structured JSON following the schema."
        )
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type((google_exceptions.ResourceExhausted, google_exceptions.ServiceUnavailable)),
        reraise=True
    )
    def _call_gemini_with_retry(self, prompt: str) -> str:
        """Call Gemini API with retry logic"""
        response = self.model.generate_content(prompt)
        return response.text
    
    def judge(self, evidence: Evidence, role_focus: Optional[str] = None) -> LLMVerdict:
        """
        Judge evidence using Gemini
        
        Args:
            evidence: Evidence bundle
            role_focus: Optional custom role focus (defaults to web realism)
            
        Returns:
            LLM verdict
        """
        # Build prompt
        focus = role_focus or self.ROLE_FOCUS
        evidence_text = self._format_evidence_for_prompt(evidence)
        
        prompt = f"""{self.BASE_RUBRIC}

{focus}

{evidence_text}

Now evaluate whether the claimed URL is the official website for this brand. Respond with JSON only."""
        
        try:
            # Call Gemini API with retry
            content = self._call_gemini_with_retry(prompt)
            
            # Parse response using Pydantic for validation
            verdict_response = VerdictResponse.model_validate_json(content)
            
            return LLMVerdict(
                model=self.model_name,
                verdict=verdict_response.verdict,
                confidence=verdict_response.confidence,
                reasoning=verdict_response.reasoning,
                signals=verdict_response.signals,
                critical_negative=verdict_response.critical_negative
            )
        
        except Exception as e:
            print(f"⚠️  Gemini judge error: {str(e)}")
            # Return uncertain verdict on error
            return LLMVerdict(
                model=self.model_name,
                verdict="UNCERTAIN",
                confidence=0.0,
                reasoning=f"Error during judgment: {str(e)}",
                signals=[],
                critical_negative=None
            )


