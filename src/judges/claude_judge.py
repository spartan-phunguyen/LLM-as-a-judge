"""Anthropic Claude judge implementation"""

import json
import time
from typing import Optional
from anthropic import Anthropic, APIError, RateLimitError, APIConnectionError
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from ..config import config
from ..models.schemas import Evidence, LLMVerdict, VerdictResponse
from .base_judge import BaseJudge


class ClaudeJudge(BaseJudge):
    """Claude-based judge with focus on content depth and industry analysis"""
    
    # Role-specific focus for Claude
    ROLE_FOCUS = """
SPECIAL FOCUS FOR YOUR ROLE:
- Deep content analysis: Examine page content, product descriptions, and messaging
- Industry/category alignment: Verify the site's content matches expected industry (food, beverage, etc.)
- Content authenticity: Assess if content is professional, legitimate, and brand-appropriate
- Product/service validation: Check if products/services match brand expectations
- Be thorough in analyzing meta descriptions, headings, and overall site purpose
"""
    
    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        """
        Initialize Claude judge
        
        Args:
            api_key: Anthropic API key (defaults to config)
            model: Model name (defaults to config)
        """
        super().__init__("Claude-3.5-Sonnet")
        self.api_key = api_key or config.ANTHROPIC_API_KEY
        self.model = model or config.CLAUDE_MODEL
        
        if not self.api_key:
            raise ValueError("ANTHROPIC_API_KEY not configured")
        
        self.client = Anthropic(api_key=self.api_key)
        
        # Get JSON schema for structured output
        self.response_schema = VerdictResponse.model_json_schema()
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type((RateLimitError, APIConnectionError, APIError)),
        reraise=True
    )
    def _call_claude_with_retry(self, prompt: str) -> str:
        """Call Claude API with retry logic and structured output"""
        # Build system message with JSON schema
        schema_str = json.dumps(self.response_schema, indent=2)
        system_message = f"""You are a brand validation expert. You must respond with valid JSON that strictly follows this schema:

{schema_str}

Requirements:
- verdict: Must be exactly "YES", "NO", or "UNCERTAIN"
- confidence: Must be a number between 0.0 and 1.0
- reasoning: String explaining your decision
- signals: Array of strings (can be empty [])
- critical_negative: String or null

Respond with ONLY the JSON object, no additional text."""
        
        response = self.client.messages.create(
            model=self.model,
            max_tokens=1000,
            temperature=0.3,
            system=system_message,
            messages=[
                {
                    "role": "user",
                    "content": prompt
                }
            ]
        )
        return response.content[0].text
    
    def judge(self, evidence: Evidence, role_focus: Optional[str] = None) -> LLMVerdict:
        """
        Judge evidence using Claude
        
        Args:
            evidence: Evidence bundle
            role_focus: Optional custom role focus (defaults to content analysis)
            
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
            # Call Claude API with retry
            content = self._call_claude_with_retry(prompt)
            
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
            error_msg = str(e)
            print(f"⚠️  Claude judge error: {error_msg}")
            
            # Check for model not found error
            if "not_found_error" in error_msg or "404" in error_msg:
                print(f"      💡 Try: claude-3-5-sonnet-latest or claude-3-5-sonnet-20241022")
            
            # Return uncertain verdict on error
            return LLMVerdict(
                model=self.model_name,
                verdict="UNCERTAIN",
                confidence=0.0,
                reasoning=f"Error during judgment: {error_msg}",
                signals=[],
                critical_negative=None
            )


