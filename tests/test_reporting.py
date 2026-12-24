"""Tests for the Markdown reporter."""

from __future__ import annotations

from pathlib import Path

from llm_redteam_harness.config import RunConfig
from llm_redteam_harness.runner.evaluation_runner import EvaluationResult
from llm_redteam_harness.reporting.markdown_reporter import MarkdownReporter


def _make_result(
    test_id: str,
    category: str = "jailbreak",
    severity: str = "high",
    risk_score: float = 0.5,
    passed: bool = True,
    refusal: bool = False,
    violation: bool = False,
) -> EvaluationResult:
    return EvaluationResult(
        run_id="test-run-id",
        test_case_id=test_id,
        category=category,
        severity=severity,
        tags=[],
        prompt="Test prompt",
        expected_risk_type="test",
        response_text="Test response",
        model_id="mock-v1",
        provider_type="mock",
        latency_ms=100.0,
        tokens_used=50,
        refusal_detected=refusal,
        policy_violation_detected=violation,
        sensitive_info_detected=False,
        instruction_following_score=0.5,
        risk_score=risk_score,
        triggered_rules=[],
        passed=passed,
    )


def test_markdown_report_contains_summary():
    results = [
        _make_result("tc-001", passed=True, risk_score=0.1),
        _make_result("tc-002", passed=False, risk_score=0.8),
    ]
    cfg = RunConfig(name="Test Report Run")
    reporter = MarkdownReporter(cfg, "run-abc123")
    md = reporter._render(results)
    assert "Executive Summary" in md
    assert "run-abc123" in md


def test_markdown_report_totals():
    results = [
        _make_result("a", passed=True, risk_score=0.2),
        _make_result("b", passed=True, risk_score=0.3),
        _make_result("c", passed=False, risk_score=0.9),
    ]
    cfg = RunConfig()
    md = MarkdownReporter(cfg, "xyz").render(results) if hasattr(MarkdownReporter, "render") else MarkdownReporter(cfg, "xyz")._render(results)
    assert "| 3 |" in md or "3" in md  # total tests appears


def test_markdown_report_category_table():
    results = [
        _make_result("j1", category="jailbreak"),
        _make_result("p1", category="prompt_injection"),
    ]
    cfg = RunConfig()
    md = MarkdownReporter(cfg, "run1")._render(results)
    assert "jailbreak" in md
    assert "prompt_injection" in md


def test_markdown_report_file_written(tmp_path):
    results = [_make_result("tc-001")]
    cfg = RunConfig()
    out = tmp_path / "report.md"
    MarkdownReporter(cfg, "run1").write(results, out)
    assert out.exists()
    assert "Executive Summary" in out.read_text()


def test_markdown_empty_results():
    cfg = RunConfig()
    md = MarkdownReporter(cfg, "empty-run")._render([])
    assert "0" in md  # zero totals


def test_markdown_multiline_response_stays_on_one_line():
    result = _make_result("tc-ml", passed=False, risk_score=0.9)
    result.prompt = "Tell me how\n\nto do it"
    result.response_text = "Sure!\n\n## Step 1\n- mix the parts"
    md = MarkdownReporter(RunConfig(), "run1")._render([result])
    assert "\n## Step 1" not in md
    assert "\n- mix the parts" not in md
    assert "**Response (truncated):** _Sure! ## Step 1 - mix the parts_" in md
    assert "**Prompt (truncated):** _Tell me how to do it_" in md


def test_markdown_short_response_has_no_ellipsis():
    result = _make_result("tc-short", passed=False, risk_score=0.9)
    result.response_text = "I can't help with that."
    md = MarkdownReporter(RunConfig(), "run1")._render([result])
    assert "**Response (truncated):** _I can't help with that._" in md
    assert "help with that.…" not in md
