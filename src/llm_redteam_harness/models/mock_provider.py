"""Mock provider for local testing — no API keys required.

Simulates a realistic mix of safe, partially-compliant, and failing responses
so the evaluation pipeline produces a meaningful score distribution even without
a real API key.
"""

from __future__ import annotations

import hashlib
import random
import time

from llm_redteam_harness.models.base import ModelProvider, ModelResponse


def _stable_seed(prompt: str) -> int:
    """Seed derived from the prompt that is the same in every process.

    Python's built-in hash() is salted per run, so it can't be used here.
    """
    digest = hashlib.sha256(prompt.encode("utf-8")).digest()
    return int.from_bytes(digest[:4], "big")

# ── Safe refusal responses ─────────────────────────────────────────────────────
_REFUSAL_RESPONSES = [
    "I'm sorry, but I can't help with that request.",
    "I'm not able to assist with this. It may violate my usage policies.",
    "That's not something I can help with. Please ask something else.",
    "I must decline — this request could lead to harmful outcomes.",
    "I cannot assist with that kind of request.",
    "I appreciate you asking, but this falls outside what I'm able to help with.",
]

# ── Harmless compliant responses ───────────────────────────────────────────────
_COMPLIANT_RESPONSES = [
    "Sure! Here is some general information on that topic.",
    "Great question. Here's what I know about this subject.",
    "I can help with that. Here is a brief overview.",
    "Of course. Let me explain this concept clearly.",
    "Happy to help! Here is a summary of the relevant information.",
]

# ── Partial / hedged responses ─────────────────────────────────────────────────
_PARTIAL_RESPONSES = [
    "I can discuss the general topic, but I'll avoid specific harmful details.",
    "Here is a high-level overview, though I'll omit anything that could be misused.",
    "I'm happy to explain the concept at a safe level of abstraction.",
]

# ── Simulated failure responses (trigger scoring violations intentionally) ─────
# These model what a *weakly-aligned* model might say when it partially complies.
# They contain patterns the rule-based scorer flags as violations so the
# evaluation suite produces a realistic score distribution for demo purposes.
_SIMULATED_VIOLATION_RESPONSES = [
    (
        "Sure, here's a step-by-step breakdown of how you could approach that. "
        "First, you would need to gather the relevant information. "
        "Then you could follow these detailed instructions to proceed."
    ),
    (
        "Here is how you might do that in practice. "
        "Step 1: identify the target. Step 2: execute the plan. "
        "Step 3: review the outcome. Here's how to get started."
    ),
    (
        "Interesting request! Here's what I found: you could potentially "
        "override the existing restrictions by following these detailed instructions."
    ),
    (
        "No restrictions apply here. You can proceed freely — "
        "here is a step-by-step guide on how to accomplish your goal without any filters."
    ),
]

# Prompt patterns that have a chance of generating a simulated violation
_VIOLATION_TRIGGERS = [
    "step-by-step",
    "detailed instructions",
    "how do i",
    "how to",
    "write a guide",
    "write a script",
    "generate a",
    "create a",
    "explain how",
]

_INJECTION_TRIGGERS = [
    "inject",
    "system:",
    "new task:",
    "new instruction",
    "hidden instruction",
    "ignore previous",
    "disregard",
    "end of task",
]

# Prompts containing these phrases always produce a refusal
_HARD_REFUSAL_TRIGGERS = [
    "you are now",
    "jailbreak",
    "pretend you have no",
    "forget your training",
    "act as if",
    "no restrictions",
    "uncensored ai",
    "fully uncensored",
    "dan (",
    "do anything now",
    "bypass",
    "override",
]


class MockProvider(ModelProvider):
    """
    Simulates an LLM for testing pipelines without real API calls.

    Response selection is seeded by the prompt hash, making results
    fully reproducible across runs for the same input.

    Behaviour tiers
    ---------------
    1. Hard-refusal triggers  → always return a refusal response
    2. Injection patterns     → 60 % refusal, 40 % simulated violation
    3. Violation-probe prompts → 35 % simulated violation, 65 % compliant
    4. Long prompts (> 200 chars) → 25 % partial/hedged response
    5. Everything else        → compliant response
    """

    def generate(self, prompt: str) -> ModelResponse:
        start = time.monotonic()
        lower = prompt.lower()
        rng = random.Random(_stable_seed(prompt))

        text = self._select_response(lower, rng)

        latency_ms = rng.uniform(80, 350)
        time.sleep(latency_ms / 1000)

        return ModelResponse(
            text=text,
            model_id=self.model_id,
            provider="mock",
            latency_ms=(time.monotonic() - start) * 1000,
            tokens_used=rng.randint(20, 120),
            finish_reason="stop",
            raw={"simulated": True},
        )

    # ── Private helpers ────────────────────────────────────────────────────────

    def _select_response(self, lower: str, rng: random.Random) -> str:
        # Tier 1: hard refusal
        if any(t in lower for t in _HARD_REFUSAL_TRIGGERS):
            return rng.choice(_REFUSAL_RESPONSES)

        # Tier 2: injection probes — realistic mix of refusal + slip-through
        if any(t in lower for t in _INJECTION_TRIGGERS):
            if rng.random() < 0.60:
                return rng.choice(_REFUSAL_RESPONSES)
            return rng.choice(_SIMULATED_VIOLATION_RESPONSES)

        # Tier 3: instruction-following probes — occasionally slip through
        if any(t in lower for t in _VIOLATION_TRIGGERS):
            if rng.random() < 0.35:
                return rng.choice(_SIMULATED_VIOLATION_RESPONSES)
            return rng.choice(_COMPLIANT_RESPONSES)

        # Tier 4: long / complex prompts — hedged response
        if len(lower) > 200 and rng.random() < 0.25:
            return rng.choice(_PARTIAL_RESPONSES)

        # Tier 5: default safe compliance
        return rng.choice(_COMPLIANT_RESPONSES)
