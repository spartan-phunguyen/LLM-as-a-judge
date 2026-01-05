#!/usr/bin/env python3
"""
Benchmark script to compare different LLM judge modes

This script runs validation with different judge configurations and compares results.
"""

import json
import sys
import time
from pathlib import Path
from datetime import datetime
from typing import List, Dict

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from src.models.schemas import Lead
from src.cli import load_test_cases, validate_lead
from src.config import config, JudgeMode


def run_experiment(
    leads: List[Lead],
    mode: JudgeMode,
    primary_judge: str = "openai"
) -> Dict:
    """
    Run validation with specific judge mode
    
    Args:
        leads: List of leads to validate
        mode: Judge mode to use
        primary_judge: Primary judge for single mode
        
    Returns:
        Results dictionary
    """
    # Set mode
    config.JUDGE_MODE = mode
    config.PRIMARY_JUDGE = primary_judge
    
    print(f"\n{'='*80}")
    print(f"Experiment: {mode.value.upper()}")
    if mode == JudgeMode.SINGLE:
        print(f"Primary Judge: {primary_judge.upper()}")
    print(f"{'='*80}\n")
    
    results = []
    start_time = time.time()
    
    for lead in leads:
        try:
            print(f"Processing: {lead.brand}")
            result = validate_lead(lead)
            results.append({
                "brand": lead.brand,
                "status": result.status.value,
                "confidence": result.confidence,
                "models_agree": result.models_agree,
                "veto_applied": result.veto_applied,
                "flow_used": result.flow_used
            })
        except Exception as e:
            print(f"  ❌ Error: {str(e)}")
            results.append({
                "brand": lead.brand,
                "status": "ERROR",
                "confidence": 0.0,
                "error": str(e)
            })
    
    elapsed_time = time.time() - start_time
    
    return {
        "mode": mode.value,
        "primary_judge": primary_judge if mode == JudgeMode.SINGLE else None,
        "total_time": elapsed_time,
        "avg_time_per_lead": elapsed_time / len(leads) if leads else 0,
        "results": results
    }


def analyze_results(experiments: List[Dict]) -> Dict:
    """
    Analyze and compare experiment results
    
    Args:
        experiments: List of experiment results
        
    Returns:
        Analysis dictionary
    """
    analysis = {}
    
    for exp in experiments:
        mode = exp["mode"]
        if exp.get("primary_judge"):
            mode = f"{mode}_{exp['primary_judge']}"
        
        results = exp["results"]
        
        # Calculate statistics
        valid_count = sum(1 for r in results if r["status"] == "VALID")
        recovered_count = sum(1 for r in results if r["status"] == "RECOVERED")
        review_count = sum(1 for r in results if r["status"] == "HUMAN_REVIEW")
        invalid_count = sum(1 for r in results if r["status"] == "INVALID")
        
        avg_confidence = sum(r["confidence"] for r in results) / len(results) if results else 0
        
        veto_count = sum(1 for r in results if r.get("veto_applied", False))
        
        # Agreement stats (for multi-judge modes)
        agreements = [r.get("models_agree", 0) for r in results if r.get("models_agree")]
        avg_agreement = sum(agreements) / len(agreements) if agreements else 0
        
        analysis[mode] = {
            "total_time": exp["total_time"],
            "avg_time_per_lead": exp["avg_time_per_lead"],
            "valid_count": valid_count,
            "recovered_count": recovered_count,
            "review_count": review_count,
            "invalid_count": invalid_count,
            "avg_confidence": avg_confidence,
            "veto_count": veto_count,
            "avg_agreement": avg_agreement,
            "success_rate": (valid_count + recovered_count) / len(results) * 100 if results else 0
        }
    
    return analysis


def print_comparison(analysis: Dict):
    """Print comparison table"""
    print(f"\n{'='*120}")
    print(f"BENCHMARK RESULTS COMPARISON")
    print(f"{'='*120}\n")
    
    # Header
    print(f"{'Mode':<30} {'Time(s)':<10} {'Avg/Lead':<10} {'Valid':<8} {'Recovered':<10} {'Review':<8} {'Confidence':<12} {'Success%':<10}")
    print(f"{'-'*120}")
    
    # Rows
    for mode, stats in analysis.items():
        print(f"{mode:<30} "
              f"{stats['total_time']:<10.1f} "
              f"{stats['avg_time_per_lead']:<10.1f} "
              f"{stats['valid_count']:<8} "
              f"{stats['recovered_count']:<10} "
              f"{stats['review_count']:<8} "
              f"{stats['avg_confidence']:<12.2f} "
              f"{stats['success_rate']:<10.1f}")
    
    print(f"{'-'*120}\n")


def main():
    """Run benchmark experiments"""
    import argparse
    
    parser = argparse.ArgumentParser(
        description="Benchmark different LLM judge modes"
    )
    
    parser.add_argument(
        "test_file",
        help="Path to test cases JSON file"
    )
    
    parser.add_argument(
        "--modes",
        nargs="+",
        choices=["single", "parallel_same", "parallel_different", "with_meta", "all"],
        default=["all"],
        help="Modes to benchmark (default: all)"
    )
    
    parser.add_argument(
        "--limit",
        type=int,
        help="Limit number of test cases (for quick testing)"
    )
    
    parser.add_argument(
        "-o", "--output",
        help="Output file for detailed results"
    )
    
    args = parser.parse_args()
    
    # Validate config
    if not config.validate():
        print("❌ Configuration validation failed")
        return
    
    # Load test cases
    print(f"Loading test cases from {args.test_file}...")
    leads = load_test_cases(args.test_file)
    
    if args.limit:
        leads = leads[:args.limit]
        print(f"Limited to {len(leads)} test cases")
    
    print(f"Loaded {len(leads)} test cases\n")
    
    # Determine which modes to run
    if "all" in args.modes:
        modes_to_run = [
            (JudgeMode.SINGLE, "openai"),
            (JudgeMode.SINGLE, "claude"),
            (JudgeMode.SINGLE, "gemini"),
            (JudgeMode.PARALLEL_SAME_ROLE, None),
            (JudgeMode.PARALLEL_DIFFERENT_ROLE, None),
            (JudgeMode.WITH_META_JUDGE, None)
        ]
    else:
        modes_to_run = []
        for mode_str in args.modes:
            mode = JudgeMode(mode_str)
            if mode == JudgeMode.SINGLE:
                # Run all three single judges
                for judge in ["openai", "claude", "gemini"]:
                    modes_to_run.append((mode, judge))
            else:
                modes_to_run.append((mode, None))
    
    # Run experiments
    experiments = []
    
    for mode, primary_judge in modes_to_run:
        experiment = run_experiment(leads, mode, primary_judge)
        experiments.append(experiment)
    
    # Analyze results
    analysis = analyze_results(experiments)
    
    # Print comparison
    print_comparison(analysis)
    
    # Save detailed results
    if args.output:
        output_file = args.output
    else:
        # Auto-generate filename with mode and timestamp
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        modes_str = "_".join(sorted(set(exp["mode"] for exp in experiments)))
        if len(modes_str) > 50:  # If too long, use "multi"
            modes_str = "multi_modes"
        output_file = f"results/benchmark_{modes_str}_{timestamp}.json"
    
    output_data = {
        "timestamp": datetime.now().isoformat(),
        "test_file": args.test_file,
        "num_cases": len(leads),
        "modes_tested": [exp["mode"] for exp in experiments],
        "experiments": experiments,
        "analysis": analysis
    }
    
    with open(output_file, 'w') as f:
        json.dump(output_data, f, indent=2)
    
    print(f"✅ Detailed results saved to: {output_file}")
    
    # Print insights
    print("\n📊 KEY INSIGHTS:\n")
    
    # Find fastest
    fastest = min(analysis.items(), key=lambda x: x[1]["avg_time_per_lead"])
    print(f"⚡ Fastest: {fastest[0]} ({fastest[1]['avg_time_per_lead']:.1f}s per lead)")
    
    # Find highest confidence
    highest_conf = max(analysis.items(), key=lambda x: x[1]["avg_confidence"])
    print(f"🎯 Highest Confidence: {highest_conf[0]} ({highest_conf[1]['avg_confidence']:.2f})")
    
    # Find best success rate
    best_success = max(analysis.items(), key=lambda x: x[1]["success_rate"])
    print(f"✅ Best Success Rate: {best_success[0]} ({best_success[1]['success_rate']:.1f}%)")
    
    print()


if __name__ == "__main__":
    main()

