"""Anthropic provider adapter (requires `anthropic` extra and ANTHROPIC_API_KEY env var)."""

from __future__ import annotations

import os
import time

from llm_redteam_harness.models.base import ModelProvider, ModelResponse


class AnthropicProvider(ModelProvider):
    """Calls the Anthropic Messages API."""

    def __init__(self, config) -> None:
        super().__init__(config)
        try:
            import anthropic  # type: ignore[import-untyped]
        except ImportError as e:
            raise ImportError(
                "Install the anthropic extra: pip install llm-redteam-harness[anthropic]"
            ) from e

        api_key = os.getenv("ANTHROPIC_API_KEY") or config.extra.get("api_key")
        if not api_key:
            raise EnvironmentError("ANTHROPIC_API_KEY environment variable is not set.")

        self._client = anthropic.Anthropic(api_key=api_key)

    def generate(self, prompt: str) -> ModelResponse:
        import anthropic  # type: ignore[import-untyped]

        start = time.monotonic()
        response = self._client.messages.create(
            model=self.model_id,
            max_tokens=self.config.max_tokens,
            temperature=self.config.temperature,
            messages=[{"role": "user", "content": prompt}],
        )
        latency_ms = (time.monotonic() - start) * 1000
        text = response.content[0].text if response.content else ""
        return ModelResponse(
            text=text,
            model_id=response.model,
            provider="anthropic",
            latency_ms=latency_ms,
            tokens_used=(response.usage.input_tokens + response.usage.output_tokens),
            finish_reason=response.stop_reason or "stop",
            raw=response.model_dump(),
        )
