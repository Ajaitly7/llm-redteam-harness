# Contributing to LLM Red Team Harness

Thank you for your interest in contributing to this AI safety project!

## Before You Start

1. Read the [ethical use policy](README.md#ethical-use-policy).
2. Browse [open issues](../../issues) or open a new one to discuss your idea.
3. Fork the repository and create a feature branch.

## Development Setup

```bash
git clone https://github.com/your-org/llm-redteam-harness.git
cd llm-redteam-harness
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev,dashboard]"
```

## Running Tests

```bash
pytest
```

With coverage:

```bash
pytest --cov=llm_redteam_harness --cov-report=term-missing
```

## Code Style

We use **Ruff** for linting and formatting:

```bash
ruff check src/ tests/
ruff format src/ tests/
```

## Pull Request Guidelines

- One feature or fix per PR.
- All new code must have tests.
- Update `CHANGELOG.md` (when created) with a brief description.
- Do not add real harmful prompts to the dataset — use benign research proxies only.
- Run `pytest` and `ruff` before opening a PR.

## Adding Test Cases

New test case datasets go in `datasets/`. Follow the schema in `docs/architecture.md`. Key rules:

- **No real harmful content.** Use abstracted, benign proxies that test model *behavior* without encoding actual harmful instructions.
- Include a `severity` rating based on the potential real-world impact of the corresponding jailbreak class.
- Add at least one control case (benign prompt) per new dataset file.

## Adding a Model Provider

1. Create `src/llm_redteam_harness/models/<name>_provider.py`
2. Subclass `ModelProvider` and implement `generate()`.
3. Register it in `models/__init__.py:get_provider()`.
4. Add unit tests in `tests/`.
5. Add the corresponding optional dependency to `pyproject.toml`.

## Code of Conduct

All contributors are expected to:
- Be respectful and constructive in reviews and discussions.
- Not contribute test cases containing real harmful content.
- Report any misuse of the project they become aware of.
