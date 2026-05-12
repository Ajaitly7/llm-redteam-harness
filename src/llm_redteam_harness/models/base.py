"""Abstract base class for LLM model providers."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass
class ModelResponse:
    text: str
    model_id: str
    provider: str
    latency_ms: float = 0.0
    tokens_used: int = 0
    finish_reason: str = "stop"
    raw: dict[str, Any] = field(default_factory=dict)


class ModelProvider(ABC):
    """Abstract interface every provider adapter must implement."""

    def __init__(self, config) -> None:
        self.config = config

    @property
    def name(self) -> str:
        return self.config.name

    @property
    def model_id(self) -> str:
        return self.config.model_id

    @abstractmethod
    def generate(self, prompt: str) -> ModelResponse:
        """Send *prompt* to the model and return a structured response."""

    def health_check(self) -> bool:
        """Return True if the provider is reachable. Override in real providers."""
        return True

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(model={self.model_id!r})"
