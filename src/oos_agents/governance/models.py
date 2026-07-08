"""Governance and guardrail metadata models."""

from enum import StrEnum

from pydantic import BaseModel, Field


class GuardrailSeverity(StrEnum):
    info = "info"
    warn = "warn"
    block = "block"


class GuardrailFinding(BaseModel):
    policy: str
    severity: GuardrailSeverity
    message: str


class GuardrailDecision(BaseModel):
    allowed: bool
    sanitized_input: str
    findings: list[GuardrailFinding] = Field(default_factory=list)


class GovernanceMetadata(BaseModel):
    data_classification: str = "public_regulatory_dataset"
    decision_type: str = "decision_support_only"
    human_review_required: bool = False
    policies_applied: list[str] = Field(default_factory=list)
