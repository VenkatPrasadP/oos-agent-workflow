"""Typed input and state for the MAF OOS workflow."""

from dataclasses import dataclass, field

from oos_agents.evaluation.models import EvaluationReport
from oos_agents.governance.models import GovernanceMetadata, GuardrailFinding
from oos_agents.context import RequestContext
from oos_agents.models import OOSOrder, QueryResponse, RiskSummary


@dataclass(frozen=True)
class OOSWorkflowInput:
    """Input message passed into the MAF workflow graph."""

    question: str
    top_k: int
    context: RequestContext


@dataclass
class OOSWorkflowState:
    """Mutable state passed between MAF executors."""

    question: str
    top_k: int
    context: RequestContext
    governed_question: str = ""
    orders: list[OOSOrder] = field(default_factory=list)
    risk_summary: RiskSummary | None = None
    answer: str = ""
    citations: list[str] = field(default_factory=list)
    agent_trace: list[str] = field(default_factory=list)
    guardrail_findings: list[GuardrailFinding] = field(default_factory=list)
    governance: GovernanceMetadata = field(default_factory=GovernanceMetadata)
    evaluation: EvaluationReport | None = None
    blocked: bool = False

    @classmethod
    def from_input(cls, workflow_input: OOSWorkflowInput) -> "OOSWorkflowState":
        return cls(
            question=workflow_input.question,
            top_k=workflow_input.top_k,
            context=workflow_input.context,
            governed_question=workflow_input.question,
            agent_trace=["maf_workflow: received question"],
        )

    def to_response(self) -> QueryResponse:
        return QueryResponse(
            correlation_id=self.context.correlation_id,
            answer=self.answer,
            risk_summary=self.risk_summary,
            citations=self.citations,
            agent_trace=self.agent_trace,
            guardrail_findings=self.guardrail_findings,
            governance=self.governance,
            evaluation=self.evaluation,
        )
