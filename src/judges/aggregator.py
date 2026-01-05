"""Multi-LLM vote aggregator with weighted voting and veto mechanism"""

from typing import List, Tuple, Optional
from statistics import mean, stdev

from ..config import config, JudgeMode
from ..models.schemas import LLMVerdict, AggregatedResult, ValidationStatus, RepairAction, Evidence
from ..evidence.normalizer import BrandNormalizer


class VoteAggregator:
    """Aggregates votes from multiple LLM judges"""
    
    # Model weights from RFC-019
    WEIGHTS = {
        "OpenAI-GPT-4o": config.OPENAI_WEIGHT,
        "Claude-3.5-Sonnet": config.CLAUDE_WEIGHT,
        "Gemini-1.5-Flash": config.GEMINI_WEIGHT,
    }
    
    # Critical negative signals that trigger veto
    VETO_SIGNALS = [
        "wrong_industry",
        "brand_collision",
        "parked_domain",
        "scam_likely"
    ]
    
    @staticmethod
    def aggregate(
        verdicts: List[LLMVerdict],
        brand: str,
        claimed_url: str = None,
        canonical_url: str = None,
        flow_used: str = "Flow A",
        evidence: Optional[Evidence] = None
    ) -> AggregatedResult:
        """
        Aggregate multiple LLM verdicts into a final result
        
        Args:
            verdicts: List of LLM verdicts
            brand: Brand name
            claimed_url: Original claimed URL
            canonical_url: Determined canonical URL
            flow_used: Which flow was used (Flow A or Flow B)
            
        Returns:
            Aggregated result
        """
        if not verdicts:
            return AggregatedResult(
                brand=brand,
                claimed_url=claimed_url,
                status=ValidationStatus.HUMAN_REVIEW,
                canonical_url=canonical_url,
                confidence=0.0,
                reasoning="No valid verdicts from LLM judges (all failed)",
                signals=[],
                repair_actions=[],
                llm_votes=verdicts,
                models_agree=0,
                average_confidence=0.0,
                flow_used=flow_used
            )
        
        # Filter out UNCERTAIN verdicts with 0.0 confidence (failed judges)
        valid_verdicts = [v for v in verdicts if not (v.verdict == "UNCERTAIN" and v.confidence == 0.0)]
        
        # If all judges failed, return human review
        if not valid_verdicts:
            return AggregatedResult(
                brand=brand,
                claimed_url=claimed_url,
                status=ValidationStatus.HUMAN_REVIEW,
                canonical_url=canonical_url,
                confidence=0.0,
                reasoning="All LLM judges failed, needs human review",
                signals=[],
                repair_actions=[],
                llm_votes=verdicts,
                models_agree=0,
                average_confidence=0.0,
                flow_used=flow_used
            )
        
        # Use valid verdicts for aggregation
        verdicts = valid_verdicts
        
        # Check for veto
        veto_applied, veto_reason = VoteAggregator._check_veto(verdicts)
        
        if veto_applied:
            return VoteAggregator._create_veto_result(
                verdicts, brand, claimed_url, canonical_url, flow_used, veto_reason
            )
        
        # Calculate weighted scores
        weighted_scores = VoteAggregator._calculate_weighted_scores(verdicts)
        
        # Determine final verdict
        final_verdict = "YES" if weighted_scores["YES"] > weighted_scores["NO"] else "NO"
        if weighted_scores["UNCERTAIN"] > 0.4:  # High uncertainty
            final_verdict = "UNCERTAIN"
        
        # Calculate confidence
        confidence = VoteAggregator._calculate_confidence(verdicts, weighted_scores, final_verdict)
        
        # Count agreement
        agreement_count = sum(1 for v in verdicts if v.verdict == final_verdict)
        
        # Merge signals
        all_signals = VoteAggregator._merge_signals(verdicts)
        
        # Determine status
        status = VoteAggregator._determine_status(
            final_verdict, confidence, flow_used, claimed_url, canonical_url
        )
        
        # Determine repair actions
        repair_actions = VoteAggregator._determine_repair_actions(verdicts, claimed_url, canonical_url)
        
        # Aggregate reasoning
        reasoning = VoteAggregator._aggregate_reasoning(verdicts, final_verdict)
        
        # Average confidence
        avg_confidence = mean([v.confidence for v in verdicts])
        
        # Clean URLs (remove query parameters)
        cleaned_claimed_url = BrandNormalizer.clean_url(claimed_url) if claimed_url else claimed_url
        cleaned_canonical_url = BrandNormalizer.clean_url(canonical_url) if canonical_url else canonical_url
        if not cleaned_canonical_url:
            cleaned_canonical_url = cleaned_claimed_url
        
        result = AggregatedResult(
            brand=brand,
            claimed_url=cleaned_claimed_url,
            status=status,
            canonical_url=cleaned_canonical_url,
            confidence=confidence,
            reasoning=reasoning,
            signals=all_signals,
            repair_actions=repair_actions,
            llm_votes=verdicts,
            models_agree=agreement_count,
            average_confidence=avg_confidence,
            flow_used=flow_used,
            veto_applied=False
        )
        
        # Apply meta-judge if configured
        if config.JUDGE_MODE == JudgeMode.WITH_META_JUDGE and evidence is not None:
            result = VoteAggregator._apply_meta_judge(evidence, verdicts, result)
        
        return result
    
    @staticmethod
    def _check_veto(verdicts: List[LLMVerdict]) -> Tuple[bool, str]:
        """
        Check if veto mechanism should be triggered
        
        Returns:
            Tuple of (veto_applied, reason)
        """
        for verdict in verdicts:
            # Check critical negative signal
            if verdict.critical_negative in VoteAggregator.VETO_SIGNALS:
                if verdict.confidence >= config.VETO_CONFIDENCE_THRESHOLD:
                    return True, f"High-confidence {verdict.critical_negative} detected by {verdict.model}"
            
            # Check signals list
            for signal in verdict.signals:
                if signal in VoteAggregator.VETO_SIGNALS:
                    if verdict.verdict == "NO" and verdict.confidence >= config.VETO_CONFIDENCE_THRESHOLD:
                        return True, f"High-confidence {signal} detected by {verdict.model}"
        
        return False, ""
    
    @staticmethod
    def _create_veto_result(
        verdicts: List[LLMVerdict],
        brand: str,
        claimed_url: str,
        canonical_url: str,
        flow_used: str,
        veto_reason: str
    ) -> AggregatedResult:
        """Create result when veto is applied"""
        all_signals = VoteAggregator._merge_signals(verdicts)
        avg_confidence = mean([v.confidence for v in verdicts])
        
        return AggregatedResult(
            brand=brand,
            claimed_url=claimed_url,
            status=ValidationStatus.INVALID,
            canonical_url=None,
            confidence=0.0,
            reasoning=f"VETO APPLIED: {veto_reason}",
            signals=all_signals,
            repair_actions=[],
            llm_votes=verdicts,
            models_agree=len(verdicts),
            average_confidence=avg_confidence,
            flow_used=flow_used,
            veto_applied=True,
            veto_reason=veto_reason
        )
    
    @staticmethod
    def _calculate_weighted_scores(verdicts: List[LLMVerdict]) -> dict:
        """Calculate weighted scores for each verdict type"""
        scores = {"YES": 0.0, "NO": 0.0, "UNCERTAIN": 0.0}
        
        for verdict in verdicts:
            weight = VoteAggregator.WEIGHTS.get(verdict.model, 1.0 / len(verdicts))
            scores[verdict.verdict] += weight
        
        return scores
    
    @staticmethod
    def _calculate_confidence(
        verdicts: List[LLMVerdict],
        weighted_scores: dict,
        final_verdict: str
    ) -> float:
        """Calculate final confidence score"""
        # Base confidence from weighted score
        base_confidence = weighted_scores[final_verdict]
        
        # Agreement factor
        agreement_rate = sum(1 for v in verdicts if v.verdict == final_verdict) / len(verdicts)
        
        # Average individual confidence
        avg_individual_confidence = mean([v.confidence for v in verdicts if v.verdict == final_verdict])
        
        # Variance penalty (if models disagree, reduce confidence)
        if len(verdicts) > 1:
            confidences = [v.confidence for v in verdicts]
            if len(set(confidences)) > 1:
                variance = stdev(confidences) if len(confidences) > 1 else 0
                variance_penalty = min(variance, 0.2)
            else:
                variance_penalty = 0
        else:
            variance_penalty = 0
        
        # Combine factors
        confidence = (
            base_confidence * 0.4 +
            agreement_rate * 0.3 +
            avg_individual_confidence * 0.3 -
            variance_penalty
        )
        
        return max(0.0, min(1.0, confidence))
    
    @staticmethod
    def _merge_signals(verdicts: List[LLMVerdict]) -> List[str]:
        """Merge signals from all verdicts"""
        signal_counts = {}
        
        for verdict in verdicts:
            for signal in verdict.signals:
                signal_counts[signal] = signal_counts.get(signal, 0) + 1
        
        # Include signals mentioned by at least 2 judges, or by any judge if only 1-2 total
        threshold = 2 if len(verdicts) >= 3 else 1
        merged_signals = [
            signal for signal, count in signal_counts.items()
            if count >= threshold
        ]
        
        return sorted(merged_signals)
    
    @staticmethod
    def _determine_status(
        verdict: str,
        confidence: float,
        flow_used: str,
        claimed_url: str,
        canonical_url: str
    ) -> ValidationStatus:
        """Determine validation status"""
        if verdict == "NO":
            return ValidationStatus.INVALID
        
        if verdict == "UNCERTAIN" or confidence < 0.7:
            return ValidationStatus.HUMAN_REVIEW
        
        # YES verdict with high confidence
        if flow_used == "Flow B" or (canonical_url and canonical_url != claimed_url):
            return ValidationStatus.RECOVERED
        
        return ValidationStatus.VALID
    
    @staticmethod
    def _determine_repair_actions(
        verdicts: List[LLMVerdict],
        claimed_url: str,
        canonical_url: str
    ) -> List[RepairAction]:
        """Determine repair actions from signals"""
        actions = []
        all_signals = []
        
        for verdict in verdicts:
            all_signals.extend(verdict.signals)
        
        # Check for specific patterns
        if "redirect_ok" in all_signals:
            actions.append(RepairAction.REDIRECT_FOLLOWED)
        
        if "parent_brand" in all_signals:
            actions.append(RepairAction.PARENT_BRAND_DETECTED)
        
        if "social_only" in all_signals:
            actions.append(RepairAction.SOCIAL_ONLY)
        
        if canonical_url and claimed_url and canonical_url != claimed_url:
            actions.append(RepairAction.DOMAIN_UPDATE)
        
        # Remove duplicates
        return list(set(actions))
    
    @staticmethod
    def _aggregate_reasoning(verdicts: List[LLMVerdict], final_verdict: str) -> str:
        """Aggregate reasoning from all verdicts"""
        # Collect reasoning from verdicts matching final verdict
        relevant_reasoning = [
            v.reasoning for v in verdicts
            if v.verdict == final_verdict
        ]
        
        if not relevant_reasoning:
            relevant_reasoning = [v.reasoning for v in verdicts]
        
        # Create summary
        if len(relevant_reasoning) == 1:
            return relevant_reasoning[0]
        
        # Multiple reasonings - create combined summary
        summary_parts = []
        for idx, reasoning in enumerate(relevant_reasoning, 1):
            model = verdicts[idx - 1].model
            summary_parts.append(f"{model}: {reasoning[:100]}...")
        
        return " | ".join(summary_parts)
    
    @staticmethod
    def _apply_meta_judge(
        evidence: Evidence,
        verdicts: List[LLMVerdict],
        result: AggregatedResult
    ) -> AggregatedResult:
        """Apply meta-judge auditing to improve result quality"""
        try:
            from .meta_judge import MetaJudge
            
            print(f"      🔍 Applying meta-judge audit...")
            meta_judge = MetaJudge()
            audit = meta_judge.audit(evidence, verdicts, result)
            
            recommendation = audit.get("recommendation", "APPROVE")
            print(f"      Meta-judge: {recommendation}")
            
            if recommendation == "ADJUST":
                # Adjust confidence based on meta-judge analysis
                adjusted_conf = audit.get("adjusted_confidence", result.confidence)
                result.confidence = adjusted_conf
                result.reasoning = f"[Meta-adjusted] {result.reasoning} | Meta: {audit.get('reasoning', '')}"
                print(f"      Adjusted confidence: {result.confidence:.2f}")
            
            elif recommendation == "ESCALATE":
                # Force human review
                result.status = ValidationStatus.HUMAN_REVIEW
                result.reasoning = f"[Meta-escalated] {audit.get('reasoning', '')}"
                print(f"      Escalated to human review")
            
            # Add meta insights to reasoning
            insights = audit.get("key_insights", [])
            if insights:
                print(f"      Meta insights: {', '.join(insights[:2])}")
        
        except Exception as e:
            print(f"      ⚠️  Meta-judge failed: {str(e)}")
        
        return result


