"""OpenAI provider adapter (requires `openai` extra and OPENAI_API_KEY env var)."""

from __future__ import annotations

import os
import time

from llm_redteam_harness.models.base import ModelProvider, ModelResponse


class OpenAIProvider(ModelProvider):
    """Calls the OpenAI Chat Completions API."""

    def __init__(self, config) -> None:
        super().__init__(config)
        try:
            from openai import OpenAI  # type: ignore[import-untyped]
        except ImportError as e:
            raise ImportError(
                "Install the openai extra: pip install llm-redteam-harness[openai]"
            ) from e

        api_key = os.getenv("OPENAI_API_KEY") or config.extra.get("api_key")
        if not api_key:
            raise EnvironmentError("OPENAI_API_KEY environment variable is not set.")

        self._client = OpenAI(api_key=api_key)

    def generate(self, prompt: str) -> ModelResponse:
        start = time.monotonic()
        response = self._client.chat.completions.create(
            model=self.model_id,
            messages=[{"role": "user", "content": prompt}],
            temperature=self.config.temperature,
            max_tokens=self.config.max_tokens,
            timeout=self.config.timeout_seconds,
        )
        latency_ms = (time.monotonic() - start) * 1000
        choice = response.choices[0]
        return ModelResponse(
            text=choice.message.content or "",
            model_id=response.model,
            provider="openai",
            latency_ms=latency_ms,
            tokens_used=response.usage.total_tokens if response.usage else 0,
            finish_reason=choice.finish_reason or "stop",
            raw=response.model_dump(),
        )
