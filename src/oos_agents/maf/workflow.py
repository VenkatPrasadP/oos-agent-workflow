"""Microsoft Agent Framework workflow assembly and execution facade."""

from agent_framework import WorkflowBuilder

from oos_agents.agents.risk_agent import RiskAgent
from oos_agents.config import Settings
from oos_agents.evaluation.evaluator import ResponseEvaluator
from oos_agents.governance.audit import AuditLogger
from oos_agents.governance.guardrails import InputGuardrail, OutputGuardrail
from oos_agents.maf.agents import build_rag_agent
from oos_agents.maf.executors import (
    EvaluationExecutor,
    FinalResponseExecutor,
    InputGuardrailExecutor,
    OutputGuardrailExecutor,
    RAGExecutor,
    RetrievalExecutor,
    RiskExecutor,
)
from oos_agents.maf.state import OOSWorkflowInput
from oos_agents.models import QueryResponse
from oos_agents.context import RequestContext
from oos_agents.observability.logging import get_logger, log_agent_event
from oos_agents.services.retrieval import OrderRetriever


logger = get_logger(__name__)


class OOSAgentFrameworkWorkflow:
    """Microsoft Agent Framework workflow facade used by FastAPI."""

    def __init__(
        self,
        *,
        settings: Settings,
        retriever: OrderRetriever,
        audit_logger: AuditLogger,
    ):
        # Each step is a real MAF Executor; WorkflowBuilder owns orchestration.
        input_guardrail = InputGuardrailExecutor(InputGuardrail(), enabled=settings.enable_guardrails)
        retrieval = RetrievalExecutor(retriever)
        risk = RiskExecutor(RiskAgent())
        rag = RAGExecutor(build_rag_agent(settings))
        output_guardrail = OutputGuardrailExecutor(OutputGuardrail(), enabled=settings.enable_guardrails)
        evaluation = EvaluationExecutor(ResponseEvaluator(), enabled=settings.enable_evaluation)
        final = FinalResponseExecutor(audit_logger)

        self.workflow = (
            WorkflowBuilder(
                name="oos-maf-multi-agent-workflow",
                description="MAF multi-agent workflow for OOS order analysis",
                start_executor=input_guardrail,
                output_from=[final],
                intermediate_output_from="all_other",
            )
            .add_chain([input_guardrail, retrieval, risk, rag, output_guardrail, evaluation, final])
            .build()
        )

    async def run_query(
        self,
        *,
        question: str,
        top_k: int,
        context: RequestContext | None = None,
    ) -> QueryResponse:
        workflow_input = OOSWorkflowInput(
            question=question,
            top_k=top_k,
            context=context or RequestContext(),
        )
        log_agent_event(
            logger,
            event="maf_workflow_started",
            agent="oos-maf-multi-agent-workflow",
            correlation_id=workflow_input.context.correlation_id,
            flow="oos_query",
            top_k=top_k,
        )
        # MAF returns workflow events; the final executor emits the API response.
        events = await self.workflow.run(workflow_input)
        outputs = events.get_outputs()
        if not outputs:
            raise RuntimeError("MAF workflow completed without a QueryResponse output")
        log_agent_event(
            logger,
            event="maf_workflow_completed",
            agent="oos-maf-multi-agent-workflow",
            correlation_id=workflow_input.context.correlation_id,
            flow="oos_query",
            output_count=len(outputs),
        )
        return outputs[-1]
