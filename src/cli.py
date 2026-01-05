"""Command-line interface for LLM-as-a-judge validation"""

import json
import argparse
from pathlib import Path
from datetime import datetime
from typing import List, Dict
from rich.console import Console
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn
from rich import print as rprint

from .models.schemas import Lead, AggregatedResult, ValidationStatus
from .flows.flow_a import flow_a_validation
from .flows.flow_b import flow_b_recovery
from .config import config
from .evidence.normalizer import BrandNormalizer

console = Console()


def load_test_cases(file_path: str) -> List[Lead]:
    """
    Load test cases from JSON file
    
    Args:
        file_path: Path to test cases JSON
        
    Returns:
        List of Lead objects
    """
    with open(file_path, 'r') as f:
        data = json.load(f)
    
    leads = []
    
    # Process all categories
    for category_name, category_data in data.get("categories", {}).items():
        for case in category_data.get("cases", []):
            lead = Lead(
                brand=case.get("brand"),
                claimed_url=case.get("claimed_url"),
                category=case.get("category"),
                notes=case.get("notes"),
                issue=case.get("issue")
            )
            leads.append(lead)
    
    return leads


def validate_lead(lead: Lead, flow_a_threshold: float = None) -> AggregatedResult:
    """
    Validate a single lead through Flow A and potentially Flow B
    
    Args:
        lead: Lead to validate
        flow_a_threshold: Confidence threshold for Flow A (defaults to config)
        
    Returns:
        Validation result
    """
    threshold = flow_a_threshold or config.FLOW_A_CONFIDENCE_THRESHOLD
    
    # Try Flow A first
    result = flow_a_validation(lead)
    
    # Check if we need Flow B
    needs_flow_b = (
        result.status == ValidationStatus.UNCERTAIN or
        result.status == ValidationStatus.HUMAN_REVIEW or
        result.confidence < threshold
    )
    
    if needs_flow_b:
        # Get search results from Flow A if available
        search_results = getattr(result, '_search_results', None)
        
        # Try Flow B recovery
        result = flow_b_recovery(lead, search_results)
    
    return result


def format_result_symbol(status: ValidationStatus) -> str:
    """Get symbol for validation status"""
    symbols = {
        ValidationStatus.VALID: "✓",
        ValidationStatus.RECOVERED: "✓",
        ValidationStatus.UNCERTAIN: "⚠",
        ValidationStatus.HUMAN_REVIEW: "⚠",
        ValidationStatus.INVALID: "✗"
    }
    return symbols.get(status, "?")


def format_result_color(status: ValidationStatus) -> str:
    """Get color for validation status"""
    colors = {
        ValidationStatus.VALID: "green",
        ValidationStatus.RECOVERED: "cyan",
        ValidationStatus.UNCERTAIN: "yellow",
        ValidationStatus.HUMAN_REVIEW: "yellow",
        ValidationStatus.INVALID: "red"
    }
    return colors.get(status, "white")


def display_results_table(results: List[Dict]):
    """Display results in a formatted table"""
    table = Table(title="Validation Results", show_header=True, header_style="bold magenta")
    
    table.add_column("Brand", style="cyan", width=20)
    table.add_column("Status", width=12)
    table.add_column("Confidence", justify="right", width=10)
    table.add_column("Flow", width=8)
    table.add_column("URL", style="dim", width=40)
    
    for result_dict in results:
        result: AggregatedResult = result_dict["result"]
        symbol = format_result_symbol(result.status)
        color = format_result_color(result.status)
        
        table.add_row(
            result.brand,
            f"[{color}]{symbol} {result.status.value}[/{color}]",
            f"{result.confidence:.2f}",
            result.flow_used,
            result.canonical_url or "N/A"
        )
    
    console.print(table)


def display_summary(results: List[Dict]):
    """Display validation summary statistics"""
    total = len(results)
    
    status_counts = {}
    flow_counts = {"Flow A": 0, "Flow B": 0}
    total_confidence = 0
    
    for result_dict in results:
        result: AggregatedResult = result_dict["result"]
        status = result.status.value
        status_counts[status] = status_counts.get(status, 0) + 1
        flow_counts[result.flow_used] = flow_counts.get(result.flow_used, 0) + 1
        total_confidence += result.confidence
    
    avg_confidence = total_confidence / total if total > 0 else 0
    
    rprint("\n[bold]Summary:[/bold]")
    rprint(f"  Total cases: {total}")
    rprint(f"  Average confidence: {avg_confidence:.2f}")
    rprint(f"\n[bold]By Status:[/bold]")
    for status, count in sorted(status_counts.items()):
        percentage = (count / total * 100) if total > 0 else 0
        rprint(f"  {status}: {count} ({percentage:.1f}%)")
    
    rprint(f"\n[bold]By Flow:[/bold]")
    for flow, count in flow_counts.items():
        percentage = (count / total * 100) if total > 0 else 0
        rprint(f"  {flow}: {count} ({percentage:.1f}%)")


def save_results(results: List[Dict], output_path: str):
    """Save validation results to JSON file"""
    output_data = {
        "timestamp": datetime.now().isoformat(),
        "judge_mode": config.JUDGE_MODE.value,
        "total_cases": len(results),
        "results": [
            {
                "brand": r["result"].brand,
                "claimed_url": r["result"].claimed_url,
                "status": r["result"].status.value,
                "canonical_url": r["result"].canonical_url,
                "confidence": r["result"].confidence,
                "flow_used": r["result"].flow_used,
                "reasoning": r["result"].reasoning,
                "signals": r["result"].signals,
                "repair_actions": [a.value for a in r["result"].repair_actions],
                "models_agree": r["result"].models_agree,
                "average_confidence": r["result"].average_confidence,
                "veto_applied": r["result"].veto_applied,
                "veto_reason": r["result"].veto_reason
            }
            for r in results
        ]
    }
    
    with open(output_path, 'w') as f:
        json.dump(output_data, f, indent=2)
    
    rprint(f"\n[green]Results saved to: {output_path}[/green]")


def run_validation(
    test_file: str,
    output_file: str = None,
    show_progress: bool = True
):
    """
    Run validation on all test cases
    
    Args:
        test_file: Path to test cases JSON
        output_file: Optional path to save results
        show_progress: Whether to show progress bar
    """
    # Validate configuration
    if not config.validate():
        rprint("[red]❌ Configuration validation failed. Please check your .env file.[/red]")
        return
    
    rprint("[bold green]LLM-as-a-Judge Brand Validation System[/bold green]\n")
    
    # Load test cases
    try:
        leads = load_test_cases(test_file)
        rprint(f"Loaded {len(leads)} test cases from {test_file}\n")
    except Exception as e:
        rprint(f"[red]Error loading test cases: {str(e)}[/red]")
        return
    
    # Process leads
    results = []
    
    if show_progress:
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
            console=console
        ) as progress:
            task = progress.add_task("[cyan]Validating leads...", total=len(leads))
            
            for lead in leads:
                try:
                    console.print(f"\n[bold]Processing: {lead.brand}[/bold]")
                    result = validate_lead(lead)
                    results.append({"lead": lead, "result": result})
                except Exception as e:
                    console.print(f"[red]  Error: {str(e)}[/red]")
                
                progress.update(task, advance=1)
    else:
        for lead in leads:
            try:
                console.print(f"\n[bold]Processing: {lead.brand}[/bold]")
                result = validate_lead(lead)
                results.append({"lead": lead, "result": result})
            except Exception as e:
                console.print(f"[red]  Error: {str(e)}[/red]")
    
    # Display results
    console.print("\n")
    display_results_table(results)
    display_summary(results)
    
    # Save results
    if output_file:
        save_results(results, output_file)
    else:
        # Default output path with mode
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        mode = config.JUDGE_MODE.value
        output_path = Path("results") / f"validation_{mode}_{timestamp}.json"
        output_path.parent.mkdir(exist_ok=True)
        save_results(results, str(output_path))


def main():
    """Main CLI entry point"""
    parser = argparse.ArgumentParser(
        description="LLM-as-a-Judge Brand Validation System"
    )
    
    parser.add_argument(
        "test_file",
        help="Path to test cases JSON file"
    )
    
    parser.add_argument(
        "-o", "--output",
        help="Output file path for results (default: results/validation_results_<timestamp>.json)"
    )
    
    parser.add_argument(
        "--no-progress",
        action="store_true",
        help="Disable progress bar"
    )
    
    args = parser.parse_args()
    
    run_validation(
        test_file=args.test_file,
        output_file=args.output,
        show_progress=not args.no_progress
    )


if __name__ == "__main__":
    main()


