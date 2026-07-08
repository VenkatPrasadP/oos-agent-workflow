"""Pydantic models exchanged by the API, workflow, and tool layers."""

from datetime import date
from enum import StrEnum

from pydantic import BaseModel, Field

from oos_agents.evaluation.models import EvaluationReport
from oos_agents.governance.models import GovernanceMetadata, GuardrailFinding


class OrderStatus(StrEnum):
    active = "ACTIVE"
    inactive = "INACTIVE"


class OOSOrder(BaseModel):
    """Normalized out-of-service order row from CSV, Socrata, or Azure AI Search."""

    dot_number: str = Field(alias="DOT_NUMBER")
    legal_name: str = Field(alias="LEGAL_NAME")
    dba_name: str | None = Field(default=None, alias="DBA_NAME")
    oos_date: date = Field(alias="OOS_DATE")
    oos_reason: str = Field(alias="OOS_REASON")
    status: OrderStatus = Field(alias="STATUS")
    rescind_date: date | None = Field(default=None, alias="RESCIND_DATE")

    @property
    def searchable_text(self) -> str:
        dba = f" dba {self.dba_name}" if self.dba_name else ""
        return (
            f"DOT {self.dot_number}: {self.legal_name}{dba}. "
            f"Reason: {self.oos_reason}. Status: {self.status}. "
            f"OOS date: {self.oos_date}. Rescind date: {self.rescind_date or 'not rescinded'}."
        )


class RetrievedOrder(BaseModel):
    """Search result wrapper with score and source metadata."""

    order: OOSOrder
    score: float
    source: str = "local_csv"


class RiskSummary(BaseModel):
    """Auditable deterministic risk summary for retrieved OOS orders."""

    dot_number: str | None = None
    total_orders: int
    active_orders: int
    severe_reasons: list[str]
    latest_oos_date: date | None
    risk_level: str
    rationale: list[str]


class QueryRequest(BaseModel):
    """External query request accepted by the FastAPI `/query` endpoint."""

    question: str
    top_k: int = Field(default=8, ge=1, le=50)
    user_id: str | None = None
    tenant_id: str | None = None


class QueryResponse(BaseModel):
    """Grounded answer plus evidence, governance, trace, and evaluation details."""

    correlation_id: str
    answer: str
    risk_summary: RiskSummary | None = None
    citations: list[str]
    agent_trace: list[str]
    guardrail_findings: list[GuardrailFinding] = Field(default_factory=list)
    governance: GovernanceMetadata = Field(default_factory=GovernanceMetadata)
    evaluation: EvaluationReport | None = None
