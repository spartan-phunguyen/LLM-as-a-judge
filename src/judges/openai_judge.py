"""OpenAI GPT-4o judge implementation"""

import json
import time
from typing import Optional
from openai import OpenAI, APIError, RateLimitError, APIConnectionError
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from ..config import config
from ..models.schemas import Evidence, LLMVerdict, VerdictResponse
from .base_judge import BaseJudge


class OpenAIJudge(BaseJudge):
    """OpenAI-based judge with focus on entity matching and collision detection"""
    
    # Role-specific focus for OpenAI
    ROLE_FOCUS = """
SPECIAL FOCUS FOR YOUR ROLE:
- Entity/brand name matching: Pay close attention to exact brand names
- Collision detection: Be highly alert to different brands with similar names
- Examples of collisions to catch:
  * Jimmy Bar (food) vs Jimmy Choo (fashion)
  * Balance Bar (food) vs Balance (other products)
- If brand names are similar but industries differ, this is likely a COLLISION → NO verdict
"""
    
    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        """
        Initialize OpenAI judge
        
        Args:
            api_key: OpenAI API key (defaults to config)
            model: Model name (defaults to config)
        """
        super().__init__("OpenAI-GPT-4o")
        self.api_key = api_key or config.OPENAI_API_KEY
        self.model = model or config.OPENAI_MODEL
        
        if not self.api_key:
            raise ValueError("OPENAI_API_KEY not configured")
        
        self.client = OpenAI(api_key=self.api_key)
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type((RateLimitError, APIConnectionError, APIError)),
        reraise=True
    )
    def _call_openai_with_retry(self, prompt: str) -> str:
        """Call OpenAI API with retry logic and structured output"""
        # Use OpenAI's structured outputs with Pydantic schema
        completion = self.client.beta.chat.completions.parse(
            model=self.model,
            messages=[
                {
                    "role": "system",
                    "content": "You are a brand validation expert. Respond with structured JSON following the schema."
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            response_format=VerdictResponse,
            temperature=0.3,
            max_tokens=500
        )
        return completion.choices[0].message.parsed
    
    def judge(self, evidence: Evidence, role_focus: Optional[str] = None) -> LLMVerdict:
        """
        Judge evidence using OpenAI
        
        Args:
            evidence: Evidence bundle
            role_focus: Optional custom role focus (defaults to entity matching)
            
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
            # Call OpenAI API with retry and get parsed response
            verdict_response = self._call_openai_with_retry(prompt)
            
            return LLMVerdict(
                model=self.model_name,
                verdict=verdict_response.verdict,
                confidence=verdict_response.confidence,
                reasoning=verdict_response.reasoning,
                signals=verdict_response.signals,
                critical_negative=verdict_response.critical_negative
            )
        
        except Exception as e:
            print(f"⚠️  OpenAI judge error: {str(e)}")
            # Return uncertain verdict on error
            return LLMVerdict(
                model=self.model_name,
                verdict="UNCERTAIN",
                confidence=0.0,
                reasoning=f"Error during judgment: {str(e)}",
                signals=[],
                critical_negative=None
            )


