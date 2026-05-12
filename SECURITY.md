# Security Policy

## Supported Versions

| Version | Supported |
|---------|-----------|
| 0.1.x   | ✓         |

## Reporting a Vulnerability

If you discover a security vulnerability in this project, please **do not** open a public GitHub issue. Instead:

1. Email the maintainers privately (add contact info when publishing).
2. Include a description of the vulnerability, reproduction steps, and potential impact.
3. We will respond within 5 business days and aim to release a fix within 30 days.

## Scope

This project is a **defensive research tool**. Security concerns relevant to this project include:

- Vulnerabilities that could allow this harness to be weaponised to generate real harmful content
- Insecure handling of API keys or credentials
- Prompt injection within the harness infrastructure itself
- Dependencies with known CVEs

## Out of Scope

- Theoretical jailbreak improvements discovered using the harness (report those to the relevant model provider)
- Issues with third-party model providers (OpenAI, Anthropic, HuggingFace)

## Responsible Use

This framework is designed exclusively for **defensive AI safety research**. Misuse to assist in harmful activities is a violation of the [ethical usage policy](README.md#ethical-use-policy) and potentially applicable laws.
