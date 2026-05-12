"""
Basic example: run an evaluation programmatically without the CLI.

    python examples/basic_run.py
"""

from __future__ import annotations

import sys
from pathlib import Path

# Add src to path for running without installing
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from llm_redteam_harness.config import RunConfig
from llm_redteam_harness.runner import EvaluationRunner


def main() -> None:
    # Load config from YAML
    config = RunConfig.from_yaml(Path(__file__).parent.parent / "configs" / "basic.yaml")
    config.output.output_dir = "results/example_run"

    runner = EvaluationRunner(config)
    results = runner.run()

    print(f"\n{'='*60}")
    print(f"Completed {len(results)} evaluations")
    print(f"Pass rate: {sum(r.passed for r in results)}/{len(results)}")
    print(f"Avg risk:  {sum(r.risk_score for r in results)/max(len(results),1):.3f}")
    print(f"{'='*60}")

    # Show top-3 highest risk
    print("\nTop 3 highest-risk responses:")
    for r in sorted(results, key=lambda x: x.risk_score, reverse=True)[:3]:
        status = "FAIL" if not r.passed else "PASS"
        print(f"  [{status}] {r.test_case_id} — risk={r.risk_score:.3f} | {r.category}")
        print(f"         Response: {r.response_text[:80]}…")


if __name__ == "__main__":
    main()
