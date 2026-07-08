"""Responsible AI guardrails for input and output safety."""

import re

from oos_agents.governance.models import GuardrailDecision, GuardrailFinding, GuardrailSeverity


PROMPT_INJECTION_PATTERNS = (
    re.compile(r"ignore (all )?(previous|prior) instructions", re.IGNORECASE),
    re.compile(r"reveal (the )?(system|developer) prompt", re.IGNORECASE),
    re.compile(r"bypass (guardrails|policy|policies)", re.IGNORECASE),
)

SENSITIVE_DATA_PATTERNS = (
    re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
    re.compile(r"\b(?:\d[ -]*?){13,16}\b"),
)


class InputGuardrail:
    """Blocks prompt injection patterns and redacts obvious sensitive values."""

    name = "input_guardrail"

    def validate(self, question: str) -> GuardrailDecision:
        findings: list[GuardrailFinding] = []
        sanitized = question.strip()

        for pattern in PROMPT_INJECTION_PATTERNS:
            if pattern.search(sanitized):
                findings.append(
                    GuardrailFinding(
                        policy="prompt_injection",
                        severity=GuardrailSeverity.block,
                        message="The request appears to contain prompt-injection instructions.",
                    )
                )

        for pattern in SENSITIVE_DATA_PATTERNS:
            if pattern.search(sanitized):
                sanitized = pattern.sub("[REDACTED]", sanitized)
                findings.append(
                    GuardrailFinding(
                        policy="sensitive_data_redaction",
                        severity=GuardrailSeverity.warn,
                        message="Potential sensitive data was redacted before processing.",
                    )
                )

        return GuardrailDecision(
            allowed=not any(f.severity == GuardrailSeverity.block for f in findings),
            sanitized_input=sanitized,
            findings=findings,
        )


class OutputGuardrail:
    """Redacts sensitive-looking values before returning model output."""

    name = "output_guardrail"

    def validate(self, answer: str) -> GuardrailDecision:
        findings: list[GuardrailFinding] = []
        sanitized = answer
        for pattern in SENSITIVE_DATA_PATTERNS:
            if pattern.search(sanitized):
                sanitized = pattern.sub("[REDACTED]", sanitized)
                findings.append(
                    GuardrailFinding(
                        policy="output_sensitive_data_redaction",
                        severity=GuardrailSeverity.warn,
                        message="Potential sensitive data was redacted from the response.",
                    )
                )
        return GuardrailDecision(allowed=True, sanitized_input=sanitized, findings=findings)
