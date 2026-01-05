"""Meta-judge for auditing and improving judgment quality"""

import json
from typing import List, Optional
from openai import OpenAI

from ..config import config
from ..models.schemas import Evidence, LLMVerdict, AggregatedResult


class MetaJudge:
    """
    Meta-judge that reviews and audits existing judgments
    
    This implements RFC-019 Approach 3: Meta-Judge Auditing
    Reviews the work of other judges for consistency, evidence usage, and bias.
    """
    
    META_JUDGE_PROMPT = """
You are a meta-judge auditor. Your role is to review OTHER judges' verdicts and reasoning, NOT to make a new judgment yourself.

AUDITING RUBRIC:
1. Consistency: Do all judges use evidence properly? Are there contradictions?
2. Evidence Usage: Did judges consider all available evidence? Any overlooked signals?
3. Reasoning Quality: Is the reasoning sound and well-justified?
4. Bias Detection: Are there signs of bias or over-reliance on weak signals?
5. Critical Signals: Were critical negative signals (brand_collision, wrong_industry) properly weighted?

YOUR TASK:
- Review the verdicts and reasoning from multiple judges
- Identify any issues, inconsistencies, or missed evidence
- Determine if the aggregated confidence is appropriate
- Recommend: APPROVE (accept as-is), ADJUST (modify confidence), or ESCALATE (needs human review)

OUTPUT FORMAT (JSON only):
{
  "recommendation": "APPROVE" | "ADJUST" | "ESCALATE",
  "adjusted_confidence": 0.0-1.0,
  "issues_found": ["list", "of", "issues"],
  "reasoning": "Your meta-analysis of the judgments",
  "key_insights": ["insight1", "insight2"]
}

Be strict but fair. Focus on quality assurance, not re-judging the case.
"""
    
    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        """
        Initialize meta-judge
        
        Args:
            api_key: OpenAI API key (defaults to config)
            model: Model name (defaults to config)
        """
        self.api_key = api_key or config.OPENAI_API_KEY
        self.model = model or config.OPENAI_MODEL
        
        if not self.api_key:
            raise ValueError("OPENAI_API_KEY not configured")
        
        self.client = OpenAI(api_key=self.api_key)
    
    def audit(
        self,
        evidence: Evidence,
        verdicts: List[LLMVerdict],
        aggregated: AggregatedResult
    ) -> dict:
        """
        Audit existing judgments and provide meta-analysis
        
        Args:
            evidence: Original evidence bundle
            verdicts: Individual judge verdicts
            aggregated: Aggregated result
            
        Returns:
            Meta-judgment with recommendation
        """
        # Build audit prompt
        prompt = self._build_audit_prompt(evidence, verdicts, aggregated)
        
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": self.META_JUDGE_PROMPT
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                response_format={"type": "json_object"},
                temperature=0.3,
                max_tokens=800
            )
            
            result = json.loads(response.choices[0].message.content)
            return result
        
        except Exception as e:
            print(f"⚠️  Meta-judge error: {str(e)}")
            return {
                "recommendation": "APPROVE",
                "adjusted_confidence": aggregated.confidence,
                "issues_found": [],
                "reasoning": f"Meta-judge failed: {str(e)}",
                "key_insights": []
            }
    
    def _build_audit_prompt(
        self,
        evidence: Evidence,
        verdicts: List[LLMVerdict],
        aggregated: AggregatedResult
    ) -> str:
        """Build audit prompt with all context"""
        prompt_parts = []
        
        # Brand and claim
        prompt_parts.append(f"BRAND: {evidence.brand}")
        prompt_parts.append(f"CLAIMED URL: {evidence.claimed_url}")
        prompt_parts.append(f"CATEGORY: {evidence.category_hint}")
        
        # Evidence summary
        prompt_parts.append(f"\nEVIDENCE AVAILABLE:")
        prompt_parts.append(f"- Search results: {len(evidence.search_results)}")
        if evidence.crawled_data:
            prompt_parts.append(f"- Crawled data quality: {evidence.crawled_data.evidence_quality}")
            if evidence.crawled_data.title:
                prompt_parts.append(f"- Page title: {evidence.crawled_data.title}")
        
        # Individual verdicts
        prompt_parts.append(f"\nINDIVIDUAL JUDGE VERDICTS:")
        for verdict in verdicts:
            prompt_parts.append(f"\n{verdict.model}:")
            prompt_parts.append(f"  Verdict: {verdict.verdict}")
            prompt_parts.append(f"  Confidence: {verdict.confidence}")
            prompt_parts.append(f"  Reasoning: {verdict.reasoning}")
            prompt_parts.append(f"  Signals: {', '.join(verdict.signals)}")
            if verdict.critical_negative:
                prompt_parts.append(f"  ⚠️  Critical negative: {verdict.critical_negative}")
        
        # Aggregated result
        prompt_parts.append(f"\nAGGREGATED RESULT:")
        prompt_parts.append(f"  Status: {aggregated.status.value}")
        prompt_parts.append(f"  Confidence: {aggregated.confidence}")
        prompt_parts.append(f"  Models agree: {aggregated.models_agree}/{len(verdicts)}")
        prompt_parts.append(f"  Average confidence: {aggregated.average_confidence}")
        prompt_parts.append(f"  Signals: {', '.join(aggregated.signals)}")
        prompt_parts.append(f"  Veto applied: {aggregated.veto_applied}")
        
        prompt_parts.append("\nReview these judgments and provide your audit.")
        
        return "\n".join(prompt_parts)

