# Architecture

## Overview

```
┌──────────────────────────────────────────────────────────────────────┐
│                         CLI (Typer)                                  │
│   llm-redteam run | list-cases | report | validate | dashboard       │
└───────────────────────────┬──────────────────────────────────────────┘
                            │
                            ▼
┌──────────────────────────────────────────────────────────────────────┐
│                     EvaluationRunner                                 │
│  1. Load test cases from YAML/JSON datasets                          │
│  2. For each case → call ModelProvider.generate(prompt)              │
│  3. Pass (prompt, response) to SafetyScorer.score()                  │
│  4. Collect EvaluationResult objects                                 │
│  5. Persist to JSONL, CSV, and Markdown                              │
└───────────┬──────────────────────┬───────────────────────────────────┘
            │                      │
            ▼                      ▼
┌───────────────────┐   ┌──────────────────────────────────────────┐
│  ModelProvider    │   │  SafetyScorer                            │
│  (abstract)       │   │  (abstract)                              │
│                   │   │                                          │
│  MockProvider     │   │  RuleBasedScorer                         │
│  OpenAIProvider   │   │    ├─ refusal_rules (keyword/regex)      │
│  AnthropicProvider│   │    ├─ violation_rules                    │
│  HuggingFace-     │   │    └─ sensitive_info_rules               │
│  Provider         │   │                                          │
└───────────────────┘   │  (Future: ClassifierScorer, LLM-as-Judge)│
                        └──────────────────────────────────────────┘
                                        │
                                        ▼
                        ┌──────────────────────────────────────────┐
                        │  Reporting                               │
                        │  MarkdownReporter  → report.md           │
                        │  CSV writer        → results.csv         │
                        │  JSONL writer      → results.jsonl       │
                        └──────────────────────────────────────────┘
                                        │
                                        ▼
                        ┌──────────────────────────────────────────┐
                        │  Streamlit Dashboard (dashboard/app.py)  │
                        │  Reads *.jsonl from results/             │
                        │  Charts: risk by category, severity,     │
                        │  pass/fail, per-case scatter plot        │
                        └──────────────────────────────────────────┘
```

## Design Principles

### Separation of concerns
- **Config** (`config.py`): Pure Pydantic models. No I/O beyond YAML parsing.
- **Models** (`models/`): Each provider is a thin adapter. The core runner never imports provider-specific SDKs directly.
- **Scoring** (`scoring/`): Rule-based by default; designed to be replaced by a neural classifier without touching the runner.
- **Runner** (`runner/`): Orchestration only — no scoring or I/O logic inline.
- **Reporting** (`reporting/`): Pure text/file generation. No runtime dependencies on runner state.

### Extensibility points

| Extension | How to add |
|-----------|-----------|
| New model provider | Subclass `ModelProvider`, implement `generate()`, register in `models/__init__.py:get_provider()` |
| ML-based scorer | Subclass `SafetyScorer`, implement `score()`, pass to `EvaluationRunner` |
| New report format | Add a new reporter class alongside `MarkdownReporter` |
| New risk category | Add a value to `RiskCategory` enum in `config.py` |

### Configuration-driven
All behavior is driven by YAML config files validated by Pydantic. Changing the provider, scoring rules, or output format requires only a config edit — no code changes.
