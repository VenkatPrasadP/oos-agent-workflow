"""Evaluation result models returned with each answer."""

from pydantic import BaseModel, Field


class EvaluationMetric(BaseModel):
    name: str
    score: float = Field(ge=0.0, le=1.0)
    passed: bool
    rationale: str


class EvaluationReport(BaseModel):
    overall_passed: bool
    metrics: list[EvaluationMetric]
