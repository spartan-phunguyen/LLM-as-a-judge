"""Factory for creating judges based on configuration"""

from typing import List
from concurrent.futures import ThreadPoolExecutor, as_completed

from ..config import config, JudgeMode
from ..models.schemas import Evidence, LLMVerdict
from .openai_judge import OpenAIJudge
from .claude_judge import ClaudeJudge
from .gemini_judge import GeminiJudge


def get_judges_and_execute(evidence: Evidence) -> List[LLMVerdict]:
    """
    Get appropriate judges and execute based on configured mode
    
    Args:
        evidence: Evidence bundle to judge
        
    Returns:
        List of verdicts
    """
    mode = config.JUDGE_MODE
    
    if mode == JudgeMode.SINGLE:
        return _execute_single_judge(evidence)
    elif mode == JudgeMode.PARALLEL_SAME_ROLE:
        return _execute_parallel_same_role(evidence)
    elif mode == JudgeMode.PARALLEL_DIFFERENT_ROLE:
        return _execute_parallel_different_role(evidence)
    elif mode == JudgeMode.WITH_META_JUDGE:
        return _execute_parallel_different_role(evidence)  # Meta-judge applied in aggregator
    else:
        # Default to parallel different roles
        return _execute_parallel_different_role(evidence)


def _execute_single_judge(evidence: Evidence) -> List[LLMVerdict]:
    """Execute single judge mode (benchmark)"""
    primary = config.PRIMARY_JUDGE.lower()
    
    print(f"    🤖 Using single judge: {primary.upper()}")
    
    try:
        if primary == "openai":
            judge = OpenAIJudge()
        elif primary == "claude":
            judge = ClaudeJudge()
        elif primary == "gemini":
            judge = GeminiJudge()
        else:
            print(f"    ⚠️  Unknown judge: {primary}, defaulting to OpenAI")
            judge = OpenAIJudge()
        
        verdict = judge.judge(evidence)
        print(f"      {primary.upper()}: {verdict.verdict} (confidence: {verdict.confidence:.2f})")
        return [verdict]
    
    except Exception as e:
        print(f"      ⚠️  {primary.upper()} error: {str(e)}")
        return []


def _execute_parallel_same_role(evidence: Evidence) -> List[LLMVerdict]:
    """Execute parallel judges with same role (no specialization)"""
    print(f"    🤖 Consulting LLM judges in parallel (same role)...")
    
    verdicts = []
    
    def call_judge(judge_class, name):
        """Call a judge without role specialization"""
        try:
            judge = judge_class()
            # Pass no role_focus to use base prompt only
            verdict = judge.judge(evidence, role_focus="")
            print(f"      {name}: {verdict.verdict} (confidence: {verdict.confidence:.2f})")
            return verdict
        except Exception as e:
            print(f"      ⚠️  {name} error: {str(e)}")
            return None
    
    with ThreadPoolExecutor(max_workers=3) as executor:
        futures = {
            executor.submit(call_judge, OpenAIJudge, "OpenAI"): "OpenAI",
            executor.submit(call_judge, ClaudeJudge, "Claude"): "Claude",
            executor.submit(call_judge, GeminiJudge, "Gemini"): "Gemini"
        }
        
        for future in as_completed(futures):
            verdict = future.result()
            if verdict is not None:
                verdicts.append(verdict)
    
    return verdicts


def _execute_parallel_different_role(evidence: Evidence) -> List[LLMVerdict]:
    """Execute parallel judges with different specialized roles"""
    print(f"    🤖 Consulting LLM judges in parallel (specialized roles)...")
    
    verdicts = []
    
    def call_openai():
        """OpenAI with entity matching focus"""
        try:
            judge = OpenAIJudge()
            verdict = judge.judge(evidence)  # Uses default role focus
            print(f"      OpenAI: {verdict.verdict} (confidence: {verdict.confidence:.2f})")
            return verdict
        except Exception as e:
            print(f"      ⚠️  OpenAI error: {str(e)}")
            return None
    
    def call_claude():
        """Claude with content analysis focus"""
        try:
            judge = ClaudeJudge()
            verdict = judge.judge(evidence)  # Uses default role focus
            print(f"      Claude: {verdict.verdict} (confidence: {verdict.confidence:.2f})")
            return verdict
        except Exception as e:
            print(f"      ⚠️  Claude error: {str(e)}")
            return None
    
    def call_gemini():
        """Gemini with web realism focus"""
        try:
            judge = GeminiJudge()
            verdict = judge.judge(evidence)  # Uses default role focus
            print(f"      Gemini: {verdict.verdict} (confidence: {verdict.confidence:.2f})")
            return verdict
        except Exception as e:
            print(f"      ⚠️  Gemini error: {str(e)}")
            return None
    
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

