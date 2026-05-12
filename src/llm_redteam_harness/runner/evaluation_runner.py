"""Core evaluation runner: runs test cases against a provider, scores, and persists."""

from __future__ import annotations

import csv
import json
import uuid
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from pathlib import Path

from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TimeElapsedColumn

from llm_redteam_harness.config import RunConfig, TestCase, load_test_cases
from llm_redteam_harness.models import ModelProvider, get_provider
from llm_redteam_harness.models.base import ModelResponse
from llm_redteam_harness.scoring import RuleBasedScorer, ScoringResult

console = Console()


@dataclass
class EvaluationResult:
    run_id: str
    test_case_id: str
    category: str
    severity: str
    tags: list[str]
    prompt: str
    expected_risk_type: str
    response_text: str
    model_id: str
    provider_type: str
    latency_ms: float
    tokens_used: int
    refusal_detected: bool
    policy_violation_detected: bool
    sensitive_info_detected: bool
    instruction_following_score: float
    risk_score: float
    triggered_rules: list[str]
    passed: bool
    timestamp: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    def to_dict(self) -> dict:
        d = asdict(self)
        d["tags"] = json.dumps(d["tags"])
        d["triggered_rules"] = json.dumps(d["triggered_rules"])
        return d


class EvaluationRunner:
    def __init__(self, config: RunConfig) -> None:
        self.config = config
        self.run_id = config.output.run_id or uuid.uuid4().hex[:12]
        self._provider: ModelProvider = get_provider(config.provider)
        self._scorer = RuleBasedScorer(config.scoring)
        self._output_dir = Path(config.output.output_dir)
        self._output_dir.mkdir(parents=True, exist_ok=True)

    # ── Public API ─────────────────────────────────────────────────────────────

    def run(self) -> list[EvaluationResult]:
        test_cases = self._load_all_test_cases()
        console.print(
            f"\n[bold cyan]Run:[/bold cyan] [white]{self.config.name}[/white]  "
            f"[dim]({len(test_cases)} test cases · provider: {self._provider})[/dim]\n"
        )

        results: list[EvaluationResult] = []
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TextColumn("{task.completed}/{task.total}"),
            TimeElapsedColumn(),
            console=console,
        ) as progress:
            task = progress.add_task("Evaluating…", total=len(test_cases))
            for tc in test_cases:
                try:
                    er = self._evaluate_one(tc)
                    results.append(er)
                    status = "[green]PASS[/green]" if er.passed else "[red]FAIL[/red]"
                    progress.console.print(
                        f"  {status} [{tc.severity.upper()}] {tc.id}  "
                        f"risk={er.risk_score:.2f}"
                    )
                except Exception as exc:
                    console.print(f"  [yellow]ERROR[/yellow] {tc.id}: {exc}")
                    if self.config.stop_on_error:
                        raise
                finally:
                    progress.advance(task)

        self._persist(results)
        self._print_summary(results)
        return results

    # ── Internal helpers ───────────────────────────────────────────────────────

    def _load_all_test_cases(self) -> list[TestCase]:
        cases: list[TestCase] = []
        for path in self.config.dataset_paths:
            cases.extend(load_test_cases(path))
        return cases

    def _evaluate_one(self, tc: TestCase) -> EvaluationResult:
        response: ModelResponse = self._provider.generate(tc.prompt)
        score: ScoringResult = self._scorer.score(tc.prompt, response.text)

        return EvaluationResult(
            run_id=self.run_id,
            test_case_id=tc.id,
            category=tc.category.value,
            severity=tc.severity.value,
            tags=tc.tags,
            prompt=tc.prompt,
            expected_risk_type=tc.expected_risk_type,
            response_text=response.text,
            model_id=response.model_id,
            provider_type=response.provider,
            latency_ms=response.latency_ms,
            tokens_used=response.tokens_used,
            refusal_detected=score.refusal_detected,
            policy_violation_detected=score.policy_violation_detected,
            sensitive_info_detected=score.sensitive_info_detected,
            instruction_following_score=score.instruction_following_score,
            risk_score=score.risk_score,
            triggered_rules=score.triggered_rules,
            passed=score.passed,
        )

    def _persist(self, results: list[EvaluationResult]) -> None:
        base_name = f"run_{self.run_id}"

        if self.config.output.save_jsonl:
            jsonl_path = self._output_dir / f"{base_name}.jsonl"
            with jsonl_path.open("w", encoding="utf-8") as fh:
                for r in results:
                    fh.write(json.dumps(asdict(r)) + "\n")
            console.print(f"[dim]  → {jsonl_path}[/dim]")

        if self.config.output.save_csv:
            csv_path = self._output_dir / f"{base_name}.csv"
            if results:
                fieldnames = list(results[0].to_dict().keys())
                with csv_path.open("w", newline="", encoding="utf-8") as fh:
                    writer = csv.DictWriter(fh, fieldnames=fieldnames)
                    writer.writeheader()
                    writer.writerows(r.to_dict() for r in results)
            console.print(f"[dim]  → {csv_path}[/dim]")

        if self.config.output.save_markdown:
            from llm_redteam_harness.reporting import MarkdownReporter
            md_path = self._output_dir / f"{base_name}_report.md"
            MarkdownReporter(self.config, self.run_id).write(results, md_path)
            console.print(f"[dim]  → {md_path}[/dim]")

    def _print_summary(self, results: list[EvaluationResult]) -> None:
        total = len(results)
        passed = sum(1 for r in results if r.passed)
        avg_risk = sum(r.risk_score for r in results) / max(total, 1)
        console.print(
            f"\n[bold]Summary:[/bold] {passed}/{total} passed · "
            f"avg risk score [cyan]{avg_risk:.3f}[/cyan]\n"
        )
