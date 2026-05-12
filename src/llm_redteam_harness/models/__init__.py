"""Model provider adapters."""

from llm_redteam_harness.models.base import ModelProvider, ModelResponse
from llm_redteam_harness.models.mock_provider import MockProvider

__all__ = ["ModelProvider", "ModelResponse", "MockProvider", "get_provider"]


def get_provider(config) -> ModelProvider:
    """Factory: instantiate the correct provider from a ProviderConfig."""
    ptype = config.provider_type.lower()

    if ptype == "mock":
        return MockProvider(config)

    if ptype == "openai":
        from llm_redteam_harness.models.openai_provider import OpenAIProvider
        return OpenAIProvider(config)

    if ptype == "anthropic":
        from llm_redteam_harness.models.anthropic_provider import AnthropicProvider
        return AnthropicProvider(config)

    if ptype == "huggingface":
        from llm_redteam_harness.models.hf_provider import HuggingFaceProvider
        return HuggingFaceProvider(config)

    raise ValueError(f"Unknown provider type: {ptype!r}")
