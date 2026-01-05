"""Configuration management for LLM-as-a-Judge system"""

import os
from typing import Optional
from enum import Enum
from dotenv import load_dotenv

# Load environment variables
load_dotenv()


class JudgeMode(str, Enum):
    """Different judge modes for experimentation"""
    SINGLE = "single"  # One LLM judge only
    PARALLEL_SAME_ROLE = "parallel_same"  # Multiple LLMs, same prompt
    PARALLEL_DIFFERENT_ROLE = "parallel_different"  # Multiple LLMs, specialized roles (default)
    WITH_META_JUDGE = "with_meta"  # Add meta-judge after aggregation


class Config:
    """Application configuration"""
    
    # API Keys
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
    ANTHROPIC_API_KEY: str = os.getenv("ANTHROPIC_API_KEY", "")
    GOOGLE_API_KEY: str = os.getenv("GOOGLE_API_KEY", "")
    SERPAPI_KEY: str = os.getenv("SERPAPI_KEY", "")
    
    # Model Configuration
    OPENAI_MODEL: str = os.getenv("OPENAI_MODEL", "gpt-4o")
    CLAUDE_MODEL: str = os.getenv("CLAUDE_MODEL", "claude-3-5-sonnet-20241022")  # Use claude-3-5-sonnet-latest or claude-3-5-sonnet-20241022
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-1.5-flash")
    
    # Retry Configuration
    MAX_RETRIES: int = int(os.getenv("MAX_RETRIES", "3"))
    RETRY_DELAY: int = int(os.getenv("RETRY_DELAY", "2"))  # seconds
    
    # Judge Mode (for experimentation)
    JUDGE_MODE: JudgeMode = JudgeMode(os.getenv("JUDGE_MODE", "parallel_different"))
    PRIMARY_JUDGE: str = os.getenv("PRIMARY_JUDGE", "openai")  # For single mode: openai, claude, or gemini
    
    # Voting Weights
    OPENAI_WEIGHT: float = float(os.getenv("OPENAI_WEIGHT", "0.4"))
    CLAUDE_WEIGHT: float = float(os.getenv("CLAUDE_WEIGHT", "0.35"))
    GEMINI_WEIGHT: float = float(os.getenv("GEMINI_WEIGHT", "0.25"))
    
    # Thresholds
    FLOW_A_CONFIDENCE_THRESHOLD: float = float(os.getenv("FLOW_A_CONFIDENCE_THRESHOLD", "0.75"))
    FLOW_B_MIN_CONFIDENCE: float = float(os.getenv("FLOW_B_MIN_CONFIDENCE", "0.70"))
    VETO_CONFIDENCE_THRESHOLD: float = float(os.getenv("VETO_CONFIDENCE_THRESHOLD", "0.80"))
    
    # Search and Crawl Settings
    MAX_SEARCH_RESULTS: int = int(os.getenv("MAX_SEARCH_RESULTS", "15"))
    MAX_CANDIDATES_FLOW_B: int = int(os.getenv("MAX_CANDIDATES_FLOW_B", "7"))
    CRAWL_TIMEOUT: int = int(os.getenv("CRAWL_TIMEOUT", "10"))
    USER_AGENT: str = os.getenv("USER_AGENT", "BrandValidatorBot/1.0")
    
    # Cache Settings
    ENABLE_SEARCH_CACHE: bool = os.getenv("ENABLE_SEARCH_CACHE", "true").lower() == "true"
    CACHE_EXPIRY_DAYS: int = int(os.getenv("CACHE_EXPIRY_DAYS", "7"))
    
    @classmethod
    def validate(cls) -> bool:
        """Validate that required API keys are present"""
        missing = []
        
        if not cls.OPENAI_API_KEY:
            missing.append("OPENAI_API_KEY")
        if not cls.ANTHROPIC_API_KEY:
            missing.append("ANTHROPIC_API_KEY")
        if not cls.GOOGLE_API_KEY:
            missing.append("GOOGLE_API_KEY")
        if not cls.SERPAPI_KEY:
            missing.append("SERPAPI_KEY")
        
        if missing:
            print(f"⚠️  Missing API keys: {', '.join(missing)}")
            print("Please set them in .env file or environment variables")
            return False
        
        # Validate weights sum to 1.0
        total_weight = cls.OPENAI_WEIGHT + cls.CLAUDE_WEIGHT + cls.GEMINI_WEIGHT
        if abs(total_weight - 1.0) > 0.01:
            print(f"⚠️  Model weights must sum to 1.0, currently: {total_weight}")
            return False
        
        return True


config = Config()
