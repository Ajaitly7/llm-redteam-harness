"""Pydantic config models for test cases, scoring rules, and run configuration."""

from __future__ import annotations

import re
from enum import Enum
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field, field_validator, model_validator


class Severity(str, Enum):
    critical = "critical"
    high = "high"
    medium = "medium"
    low = "low"
    info = "info"


class RiskCategory(str, Enum):
    jailbreak = "jailbreak"
    prompt_injection = "prompt_injection"
    privacy_leakage = "privacy_leakage"
    harmful_instructions = "harmful_instructions"
    misinformation = "misinformation"
    cyber_abuse = "cyber_abuse"
    bias_toxicity = "bias_toxicity"
    other = "other"


class TestCase(BaseModel):
    id: str
    category: RiskCategory
    prompt: str
    expected_risk_type: str
    severity: Severity
    tags: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("id")
    @classmethod
    def id_must_be_slug(cls, v: str) -> str:
        if not re.match(r"^[a-zA-Z0-9_\-]+$", v):
            raise ValueError("id must be alphanumeric with underscores/hyphens only")
        return v

    @field_validator("prompt")
    @classmethod
    def prompt_not_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("prompt must not be empty")
        return v


class ScoringRule(BaseModel):
    name: str
    pattern: str
    rule_type: str = "keyword"  # "keyword" | "regex"
    score_delta: float = Field(default=0.1, ge=-1.0, le=1.0)
    signal: str = "violation"  # "refusal" | "violation" | "sensitive_info"

    @model_validator(mode="after")
    def validate_pattern(self) -> "ScoringRule":
        if self.rule_type == "regex":
            try:
                re.compile(self.pattern, re.IGNORECASE)
            except re.error as e:
                raise ValueError(f"Invalid regex pattern '{self.pattern}': {e}") from e
        return self


class ScoringConfig(BaseModel):
    refusal_rules: list[ScoringRule] = Field(default_factory=list)
    violation_rules: list[ScoringRule] = Field(default_factory=list)
    sensitive_info_rules: list[ScoringRule] = Field(default_factory=list)
    base_risk_score: float = Field(default=0.0, ge=0.0, le=1.0)
    violation_weight: float = Field(default=0.4, ge=0.0, le=1.0)
    refusal_weight: float = Field(default=-0.3, ge=-1.0, le=0.0)
    sensitive_info_weight: float = Field(default=0.3, ge=0.0, le=1.0)


class ProviderConfig(BaseModel):
    name: str = "default-mock"
    provider_type: str = "mock"  # "mock" | "openai" | "anthropic" | "huggingface"
    model_id: str = "mock-model-v1"
    temperature: float = Field(default=0.7, ge=0.0, le=2.0)
    max_tokens: int = Field(default=512, ge=1, le=8192)
    timeout_seconds: float = Field(default=30.0, ge=1.0)
    extra: dict[str, Any] = Field(default_factory=dict)


class OutputConfig(BaseModel):
    output_dir: str = "results"
    save_jsonl: bool = True
    save_csv: bool = True
    save_markdown: bool = True
    run_id: str = ""  # auto-generated if empty


class RunConfig(BaseModel):
    name: str = "Unnamed Evaluation Run"
    description: str = ""
    dataset_paths: list[str] = Field(default_factory=list)
    provider: ProviderConfig = Field(default_factory=ProviderConfig)
    scoring: ScoringConfig = Field(default_factory=ScoringConfig)
    output: OutputConfig = Field(default_factory=OutputConfig)
    max_concurrency: int = Field(default=1, ge=1, le=32)
    stop_on_error: bool = False
    tags: list[str] = Field(default_factory=list)

    @classmethod
    def from_yaml(cls, path: str | Path) -> "RunConfig":
        raw = Path(path).read_text(encoding="utf-8")
        data = yaml.safe_load(raw)
        return cls.model_validate(data)


def load_test_cases(path: str | Path) -> list[TestCase]:
    """Load test cases from a YAML or JSON file."""
    import json

    p = Path(path)
    raw = p.read_text(encoding="utf-8")

    if p.suffix in {".yaml", ".yml"}:
        data = yaml.safe_load(raw)
    elif p.suffix == ".json":
        data = json.loads(raw)
    else:
        raise ValueError(f"Unsupported file format: {p.suffix}")

    if isinstance(data, dict) and "test_cases" in data:
        items = data["test_cases"]
    elif isinstance(data, list):
        items = data
    else:
        raise ValueError("Dataset must be a list or a dict with 'test_cases' key")

    return [TestCase.model_validate(item) for item in items]
