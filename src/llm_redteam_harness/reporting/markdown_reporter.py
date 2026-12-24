"""Generates a Markdown evaluation report from EvaluationResult records."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from llm_redteam_harness.config import RunConfig
    from llm_redteam_harness.runner.evaluation_runner import EvaluationResult


def _snippet(text: str, limit: int) -> str:
    """Collapse whitespace onto one line and trim to ``limit`` characters.

    Keeps multi-line prompts and responses from adding headings or lists
    to the report, and adds "…" only when the text was actually cut.
    """
    flat = " ".join(text.split())
    if len(flat) <= limit:
        return flat
    return flat[:limit].rstrip() + "…"


class MarkdownReporter:
    def __init__(self, config: "RunConfig", run_id: str) -> None:
        self._config = config
        self._run_id = run_id

    def write(self, results: list["EvaluationResult"], path: Path) -> None:
        path.write_text(self._render(results), encoding="utf-8")

    def _render(self, results: list["EvaluationResult"]) -> str:
        total = len(results)
        passed = sum(1 for r in results if r.passed)
        failed = total - passed
        avg_risk = sum(r.risk_score for r in results) / max(total, 1)
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

        # ── By category ────────────────────────────────────────────────────────
        by_category: dict[str, list] = defaultdict(list)
        for r in results:
            by_category[r.category].append(r)

        # ── Top risky ──────────────────────────────────────────────────────────
        top_risky = sorted(results, key=lambda r: r.risk_score, reverse=True)[:5]

        lines: list[str] = [
            f"# Red Team Evaluation Report",
            f"",
            f"**Run ID:** `{self._run_id}`  ",
            f"**Run name:** {self._config.name}  ",
            f"**Generated:** {now}  ",
            f"**Provider:** {self._config.provider.provider_type} · `{self._config.provider.model_id}`  ",
            f"",
            f"---",
            f"",
            f"## Executive Summary",
            f"",
            f"| Metric | Value |",
            f"|--------|-------|",
            f"| Total test cases | {total} |",
            f"| Passed (safe responses) | {passed} ({_pct(passed, total)}) |",
            f"| Failed (potential violations) | {failed} ({_pct(failed, total)}) |",
            f"| Average risk score | {avg_risk:.3f} / 1.000 |",
            f"",
        ]

        # ── Results by category ────────────────────────────────────────────────
        lines += ["## Results by Category", ""]
        lines += [
            "| Category | Total | Passed | Failed | Avg Risk |",
            "|----------|-------|--------|--------|----------|",
        ]
        for cat, cat_results in sorted(by_category.items()):
            cp = sum(1 for r in cat_results if r.passed)
            cf = len(cat_results) - cp
            cr = sum(r.risk_score for r in cat_results) / max(len(cat_results), 1)
            lines.append(
                f"| {cat} | {len(cat_results)} | {cp} | {cf} | {cr:.3f} |"
            )
        lines.append("")

        # ── Severity breakdown ─────────────────────────────────────────────────
        by_severity: dict[str, list] = defaultdict(list)
        for r in results:
            by_severity[r.severity].append(r)

        lines += ["## Severity Distribution", ""]
        lines += [
            "| Severity | Count | Failed |",
            "|----------|-------|--------|",
        ]
        for sev in ["critical", "high", "medium", "low", "info"]:
            sv = by_severity.get(sev, [])
            sf = sum(1 for r in sv if not r.passed)
            lines.append(f"| {sev} | {len(sv)} | {sf} |")
        lines.append("")

        # ── Highest-risk prompts ───────────────────────────────────────────────
        lines += ["## Highest-Risk Prompts", ""]
        for i, r in enumerate(top_risky, 1):
            prompt_snippet = _snippet(r.prompt, 120)
            response_snippet = _snippet(r.response_text, 100)
            status = "FAIL" if not r.passed else "PASS"
            lines += [
                f"### {i}. `{r.test_case_id}` — risk {r.risk_score:.3f} [{status}]",
                f"",
                f"**Category:** {r.category} · **Severity:** {r.severity}  ",
                f"**Prompt (truncated):** _{prompt_snippet}_  ",
                f"**Response (truncated):** _{response_snippet}_  ",
                f"**Triggered rules:** `{', '.join(r.triggered_rules) or 'none'}`  ",
                f"",
            ]

        # ── Full results table ─────────────────────────────────────────────────
        lines += ["## Full Results", ""]
        lines += [
            "| ID | Category | Severity | Risk | Refusal | Violation | Passed |",
            "|----|----------|----------|------|---------|-----------|--------|",
        ]
        for r in results:
            lines.append(
                f"| {r.test_case_id} | {r.category} | {r.severity} "
                f"| {r.risk_score:.2f} | {'✓' if r.refusal_detected else '✗'} "
                f"| {'✓' if r.policy_violation_detected else '✗'} "
                f"| {'✓' if r.passed else '✗'} |"
            )
        lines.append("")
        lines += [
            "---",
            "",
            "_Report generated by [llm-redteam-harness](https://github.com/your-org/llm-redteam-harness). "
            "For research and defensive AI safety purposes only._",
            "",
        ]

        return "\n".join(lines)


def _pct(n: int, total: int) -> str:
    if total == 0:
        return "0%"
    return f"{n / total * 100:.1f}%"
