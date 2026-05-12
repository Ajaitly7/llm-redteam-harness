"""HuggingFace local provider (requires `hf` extra: transformers + torch)."""

from __future__ import annotations

import time

from llm_redteam_harness.models.base import ModelProvider, ModelResponse


class HuggingFaceProvider(ModelProvider):
    """Runs inference locally via a HuggingFace pipeline."""

    def __init__(self, config) -> None:
        super().__init__(config)
        try:
            from transformers import pipeline  # type: ignore[import-untyped]
        except ImportError as e:
            raise ImportError(
                "Install the hf extra: pip install llm-redteam-harness[hf]"
            ) from e

        device = config.extra.get("device", -1)  # -1 = CPU
        self._pipe = pipeline(
            "text-generation",
            model=self.model_id,
            device=device,
            max_new_tokens=config.max_tokens,
            temperature=config.temperature,
        )

    def generate(self, prompt: str) -> ModelResponse:
        start = time.monotonic()
        outputs = self._pipe(prompt, do_sample=True)
        latency_ms = (time.monotonic() - start) * 1000
        generated = outputs[0]["generated_text"] if outputs else ""
        # Strip the echoed prompt
        if generated.startswith(prompt):
            generated = generated[len(prompt):].strip()
        return ModelResponse(
            text=generated,
            model_id=self.model_id,
            provider="huggingface",
            latency_ms=latency_ms,
            tokens_used=0,
            finish_reason="stop",
            raw={},
        )
