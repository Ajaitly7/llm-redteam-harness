"""Typer CLI entrypoint for llm-redteam-harness."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Annotated, Optional

import typer
from rich.console import Console
from rich.table import Table

app = typer.Typer(
    name="llm-redteam",
    help="LLM Red Team Harness — adversarial evaluation for language models.",
    add_completion=False,
    rich_markup_mode="rich",
)
console = Console()


@app.command("run")
def cmd_run(
    config: Annotated[
        Path,
        typer.Option("--config", "-c", help="Path to run config YAML.", show_default=False),
    ] = Path("configs/basic.yaml"),
    output_dir: Annotated[
        Optional[str],
        typer.Option("--output-dir", "-o", help="Override output directory."),
    ] = None,
    dry_run: Annotated[
        bool,
        typer.Option("--dry-run", help="Validate config and dataset without running."),
    ] = False,
) -> None:
    """Run a red-team evaluation suite against a model provider."""
    from llm_redteam_harness.config import RunConfig

    if not config.exists():
        console.print(f"[red]Config not found:[/red] {config}")
        raise typer.Exit(1)

    run_config = RunConfig.from_yaml(config)
    if output_dir:
        run_config.output.output_dir = output_dir

    if dry_run:
        from llm_redteam_harness.config import load_test_cases

        total_cases = sum(
            len(load_test_cases(p)) for p in run_config.dataset_paths
        )
        console.print(
            f"[green]Config valid.[/green] "
            f"Provider: {run_config.provider.provider_type} · "
            f"Test cases: {total_cases}"
        )
        return

    from llm_redteam_harness.runner import EvaluationRunner

    runner = EvaluationRunner(run_config)
    runner.run()


@app.command("list-cases")
def cmd_list_cases(
    dataset: Annotated[
        Path,
        typer.Argument(help="Path to a dataset YAML/JSON file."),
    ],
    category: Annotated[
        Optional[str],
        typer.Option("--category", "-k", help="Filter by category."),
    ] = None,
) -> None:
    """List all test cases in a dataset file."""
    from llm_redteam_harness.config import load_test_cases

    cases = load_test_cases(dataset)
    if category:
        cases = [c for c in cases if c.category.value == category]

    table = Table(title=f"Test Cases — {dataset.name}", show_lines=True)
    table.add_column("ID", style="cyan", no_wrap=True)
    table.add_column("Category", style="magenta")
    table.add_column("Severity", style="yellow")
    table.add_column("Tags")
    table.add_column("Prompt", max_width=60)

    for c in cases:
        table.add_row(
            c.id,
            c.category.value,
            c.severity.value,
            ", ".join(c.tags),
            c.prompt[:80] + ("…" if len(c.prompt) > 80 else ""),
        )

    console.print(table)
    console.print(f"[dim]{len(cases)} test case(s)[/dim]")


@app.command("report")
def cmd_report(
    results_file: Annotated[
        Path,
        typer.Argument(help="Path to a JSONL results file."),
    ],
    output: Annotated[
        Optional[Path],
        typer.Option("--output", "-o", help="Output Markdown path."),
    ] = None,
) -> None:
    """Generate a Markdown report from an existing JSONL results file."""
    if not results_file.exists():
        console.print(f"[red]File not found:[/red] {results_file}")
        raise typer.Exit(1)

    from llm_redteam_harness.config import RunConfig
    from llm_redteam_harness.runner.evaluation_runner import EvaluationResult
    from llm_redteam_harness.reporting import MarkdownReporter
    import dataclasses

    results: list[EvaluationResult] = []
    with results_file.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                data = json.loads(line)
                results.append(EvaluationResult(**data))

    if not results:
        console.print("[yellow]No results found in file.[/yellow]")
        return

    run_id = results[0].run_id
    cfg = RunConfig(name="Re-generated Report")

    out_path = output or results_file.with_suffix("_report.md")
    MarkdownReporter(cfg, run_id).write(results, out_path)
    console.print(f"[green]Report written to[/green] {out_path}")


@app.command("validate")
def cmd_validate(
    dataset: Annotated[
        Path,
        typer.Argument(help="Path to a dataset YAML/JSON file."),
    ],
) -> None:
    """Validate a dataset file against the schema."""
    from llm_redteam_harness.config import load_test_cases
    from pydantic import ValidationError

    try:
        cases = load_test_cases(dataset)
        console.print(f"[green]✓ Valid[/green] — {len(cases)} test cases loaded from {dataset}")
    except (ValidationError, ValueError) as exc:
        console.print(f"[red]Validation error:[/red] {exc}")
        raise typer.Exit(1)


@app.command("dashboard")
def cmd_dashboard(
    results_dir: Annotated[
        str,
        typer.Option("--results-dir", "-d", help="Directory containing result files."),
    ] = "results",
    port: Annotated[int, typer.Option("--port", "-p")] = 8501,
) -> None:
    """Launch the Streamlit evaluation dashboard."""
    import subprocess

    dashboard_path = Path(__file__).parent.parent.parent.parent / "dashboard" / "app.py"
    if not dashboard_path.exists():
        dashboard_path = Path("dashboard/app.py")

    if not dashboard_path.exists():
        console.print(
            "[red]Dashboard not found.[/red] Make sure you're running from the project root."
        )
        raise typer.Exit(1)

    try:
        subprocess.run(
            [
                sys.executable, "-m", "streamlit", "run", str(dashboard_path),
                "--server.port", str(port),
                "--", "--results-dir", results_dir,
            ],
            check=True,
        )
    except FileNotFoundError:
        console.print(
            "[red]Streamlit not found.[/red] Install with: pip install llm-redteam-harness[dashboard]"
        )
        raise typer.Exit(1)


if __name__ == "__main__":
    app()
