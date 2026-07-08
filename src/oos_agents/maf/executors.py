"""Typed MAF executors that implement the multi-agent workflow steps."""

import re
from typing import Never

from agent_framework import Agent, Executor, WorkflowContext, handler

from oos_agents.evaluation.evaluator import ResponseEvaluator
from oos_agents.governance.audit import AuditLogger
from oos_agents.governance.guardrails import InputGuardrail, OutputGuardrail
from oos_agents.governance.models import GovernanceMetadata, GuardrailFinding
from oos_agents.maf.state import OOSWorkflowInput, OOSWorkflowState
from oos_agents.models import QueryResponse
from oos_agents.observability.logging import get_logger, log_agent_event, log_workflow_step
from oos_agents.observability.telemetry import agent_span
from oos_agents.services.retrieval import OrderRetriever


DOT_PATTERN = re.compile(r"\bdot(?:\s+number)?\s*#?:?\s*(\d{3,8})\b", re.IGNORECASE)
logger = get_logger(__name__)
STEP_INPUT_GUARDRAIL = (1, "input_guardrail")
STEP_RETRIEVAL = (2, "retrieval")
STEP_RISK = (3, "risk_scoring")
STEP_RAG = (4, "rag_generation")
STEP_OUTPUT_GUARDRAIL = (5, "output_guardrail")
STEP_EVALUATION = (6, "evaluation")
STEP_FINAL_RESPONSE = (7, "final_response")


class InputGuardrailExecutor(Executor):
    """Validates user input before retrieval or model calls."""

    def __init__(self, guardrail: InputGuardrail, enabled: bool = True):
        super().__init__(id="input-guardrail-agent")
        self.guardrail = guardrail
        self.enabled = enabled

    @handler
    async def run(self, workflow_input: OOSWorkflowInput, ctx: WorkflowContext[OOSWorkflowState]) -> None:
        state = OOSWorkflowState.from_input(workflow_input)
        log_workflow_step(
            logger,
            step_number=STEP_INPUT_GUARDRAIL[0],
            step_name=STEP_INPUT_GUARDRAIL[1],
            phase="started",
            agent=self.id,
            correlation_id=state.context.correlation_id,
            guardrails_enabled=self.enabled,
        )
        if not self.enabled:
            log_workflow_step(
                logger,
                step_number=STEP_INPUT_GUARDRAIL[0],
                step_name=STEP_INPUT_GUARDRAIL[1],
                phase="completed",
                agent=self.id,
                correlation_id=state.context.correlation_id,
                allowed=True,
                skipped=True,
            )
            await ctx.send_message(state)
            return

        decision = self.guardrail.validate(workflow_input.question)
        state.governed_question = decision.sanitized_input
        state.guardrail_findings.extend(decision.findings)
        state.agent_trace.append(f"input_guardrail_agent: allowed={decision.allowed}")
        log_agent_event(
            logger,
            event="input_guardrail_evaluated",
            agent=self.id,
            correlation_id=state.context.correlation_id,
            allowed=decision.allowed,
            findings_count=len(decision.findings),
        )
        if not decision.allowed:
            state.blocked = True
            state.answer = "I cannot process this request because it conflicts with safety policy."
            state.governance = GovernanceMetadata(
                human_review_required=True,
            policies_applied=[finding.policy for finding in state.guardrail_findings],
        )
        log_workflow_step(
            logger,
            step_number=STEP_INPUT_GUARDRAIL[0],
            step_name=STEP_INPUT_GUARDRAIL[1],
            phase="completed",
            agent=self.id,
            correlation_id=state.context.correlation_id,
            allowed=decision.allowed,
            findings_count=len(decision.findings),
            blocked=state.blocked,
        )
        await ctx.send_message(state)


class RetrievalExecutor(Executor):
    """Retrieves OOS evidence from the configured retriever."""

    def __init__(self, retriever: OrderRetriever):
        super().__init__(id="retrieval-agent")
        self.retriever = retriever

    @handler
    async def run(self, state: OOSWorkflowState, ctx: WorkflowContext[OOSWorkflowState]) -> None:
        if state.blocked:
            await ctx.send_message(state)
            return
        log_workflow_step(
            logger,
            step_number=STEP_RETRIEVAL[0],
            step_name=STEP_RETRIEVAL[1],
            phase="started",
            agent=self.id,
            correlation_id=state.context.correlation_id,
            top_k=state.top_k,
        )
        with agent_span("maf.retrieval", correlation_id=state.context.correlation_id):
            dot_match = DOT_PATTERN.search(state.governed_question)
            if dot_match:
                state.orders = self.retriever.lookup_dot(dot_match.group(1))
                state.agent_trace.append(f"retrieval_agent: exact DOT lookup found {len(state.orders)} row(s)")
                mode = "dot_lookup"
            else:
                retrieved = self.retriever.search(state.governed_question, top_k=state.top_k)
                state.orders = [item.order for item in retrieved]
                state.agent_trace.append(f"retrieval_agent: retrieved {len(retrieved)} row(s)")
                mode = "search"
        log_agent_event(
            logger,
            event="retrieval_completed",
            agent=self.id,
            correlation_id=state.context.correlation_id,
            mode=mode,
            order_count=len(state.orders),
        )
        log_workflow_step(
            logger,
            step_number=STEP_RETRIEVAL[0],
            step_name=STEP_RETRIEVAL[1],
            phase="completed",
            agent=self.id,
            correlation_id=state.context.correlation_id,
            mode=mode,
            order_count=len(state.orders),
        )
        await ctx.send_message(state)


class RiskExecutor(Executor):
    """Runs deterministic risk scoring over retrieved evidence."""

    def __init__(self, risk_agent: object):
        super().__init__(id="risk-agent")
        self.risk_agent = risk_agent

    @handler
    async def run(self, state: OOSWorkflowState, ctx: WorkflowContext[OOSWorkflowState]) -> None:
        if state.blocked:
            await ctx.send_message(state)
            return
        log_workflow_step(
            logger,
            step_number=STEP_RISK[0],
            step_name=STEP_RISK[1],
            phase="started",
            agent=self.id,
            correlation_id=state.context.correlation_id,
            order_count=len(state.orders),
        )
        with agent_span("maf.risk", correlation_id=state.context.correlation_id):
            state.risk_summary = self.risk_agent.summarize(state.orders)
        state.agent_trace.append(f"risk_agent: risk={state.risk_summary.risk_level}")
        log_agent_event(
            logger,
            event="risk_completed",
            agent=self.id,
            correlation_id=state.context.correlation_id,
            risk_level=state.risk_summary.risk_level,
            active_orders=state.risk_summary.active_orders,
            total_orders=state.risk_summary.total_orders,
        )
        log_workflow_step(
            logger,
            step_number=STEP_RISK[0],
            step_name=STEP_RISK[1],
            phase="completed",
            agent=self.id,
            correlation_id=state.context.correlation_id,
            risk_level=state.risk_summary.risk_level,
            active_orders=state.risk_summary.active_orders,
            total_orders=state.risk_summary.total_orders,
        )
        await ctx.send_message(state)


class RAGExecutor(Executor):
    """Invokes the MAF RAG Agent to produce the grounded answer."""

    def __init__(self, rag_agent: Agent):
        super().__init__(id="rag-agent-executor")
        self.rag_agent = rag_agent

    @handler
    async def run(self, state: OOSWorkflowState, ctx: WorkflowContext[OOSWorkflowState]) -> None:
        if state.blocked:
            await ctx.send_message(state)
            return
        if state.risk_summary is None:
            raise ValueError("Risk summary is required before RAG generation")
        log_workflow_step(
            logger,
            step_number=STEP_RAG[0],
            step_name=STEP_RAG[1],
            phase="started",
            agent=self.id,
            correlation_id=state.context.correlation_id,
            context_order_count=len(state.orders),
        )

        if not state.orders:
            local_answer = "I could not find matching out-of-service orders in the selected data source."
        else:
            lead = (
                f"Found {len(state.orders)} relevant order(s). "
                f"Risk level is {state.risk_summary.risk_level}; "
                f"{state.risk_summary.active_orders} order(s) are active."
            )
            examples = " ".join(
                f"DOT {order.dot_number} ({order.legal_name}) had '{order.oos_reason}' on {order.oos_date}."
                for order in state.orders[:3]
            )
            local_answer = f"{lead} {examples}"

        context = "\n".join(order.searchable_text for order in state.orders[:12])
        prompt = (
            "Answer using only the out-of-service order context. "
            "Be concise, cite DOT numbers, and do not invent facts.\n\n"
            f"Question: {state.governed_question}\n\n"
            f"Risk summary: {state.risk_summary.model_dump_json()}\n\n"
            f"Context:\n{context}\n\n"
            f"LOCAL_GROUNDED_ANSWER:\n{local_answer}"
        )
        with agent_span("maf.rag", correlation_id=state.context.correlation_id):
            response = await self.rag_agent.run(prompt)
        state.answer = response.text or local_answer
        state.agent_trace.append("rag_agent: generated grounded answer via Microsoft Agent Framework Agent")
        log_agent_event(
            logger,
            event="rag_completed",
            agent=self.id,
            correlation_id=state.context.correlation_id,
            answer_length=len(state.answer),
            context_order_count=len(state.orders),
        )
        log_workflow_step(
            logger,
            step_number=STEP_RAG[0],
            step_name=STEP_RAG[1],
            phase="completed",
            agent=self.id,
            correlation_id=state.context.correlation_id,
            answer_length=len(state.answer),
            context_order_count=len(state.orders),
        )
        await ctx.send_message(state)


class OutputGuardrailExecutor(Executor):
    """Applies response guardrails after model generation."""

    def __init__(self, guardrail: OutputGuardrail, enabled: bool = True):
        super().__init__(id="output-guardrail-agent")
        self.guardrail = guardrail
        self.enabled = enabled

    @handler
    async def run(self, state: OOSWorkflowState, ctx: WorkflowContext[OOSWorkflowState]) -> None:
        log_workflow_step(
            logger,
            step_number=STEP_OUTPUT_GUARDRAIL[0],
            step_name=STEP_OUTPUT_GUARDRAIL[1],
            phase="started",
            agent=self.id,
            correlation_id=state.context.correlation_id,
            guardrails_enabled=self.enabled,
            blocked=state.blocked,
        )
        if not state.blocked and self.enabled:
            decision = self.guardrail.validate(state.answer)
            state.answer = decision.sanitized_input
            state.guardrail_findings.extend(decision.findings)
            state.agent_trace.append(f"output_guardrail_agent: allowed={decision.allowed}")
            log_agent_event(
                logger,
                event="output_guardrail_evaluated",
                agent=self.id,
                correlation_id=state.context.correlation_id,
                allowed=decision.allowed,
                findings_count=len(decision.findings),
            )
            allowed = decision.allowed
            findings_count = len(decision.findings)
        else:
            allowed = True
            findings_count = 0
        log_workflow_step(
            logger,
            step_number=STEP_OUTPUT_GUARDRAIL[0],
            step_name=STEP_OUTPUT_GUARDRAIL[1],
            phase="completed",
            agent=self.id,
            correlation_id=state.context.correlation_id,
            allowed=allowed,
            findings_count=findings_count,
            skipped=state.blocked or not self.enabled,
        )
        await ctx.send_message(state)


class EvaluationExecutor(Executor):
    """Scores answer quality before returning to the API."""

    def __init__(self, evaluator: ResponseEvaluator, enabled: bool = True):
        super().__init__(id="evaluation-agent")
        self.evaluator = evaluator
        self.enabled = enabled

    @handler
    async def run(self, state: OOSWorkflowState, ctx: WorkflowContext[OOSWorkflowState]) -> None:
        log_workflow_step(
            logger,
            step_number=STEP_EVALUATION[0],
            step_name=STEP_EVALUATION[1],
            phase="started",
            agent=self.id,
            correlation_id=state.context.correlation_id,
            evaluation_enabled=self.enabled,
            blocked=state.blocked,
        )
        if not state.blocked and self.enabled:
            state.evaluation = self.evaluator.evaluate(
                question=state.governed_question,
                answer=state.answer,
                orders=state.orders,
            )
            state.agent_trace.append(f"evaluation_agent: overall_passed={state.evaluation.overall_passed}")
            log_agent_event(
                logger,
                event="evaluation_completed",
                agent=self.id,
                correlation_id=state.context.correlation_id,
                overall_passed=state.evaluation.overall_passed,
                metric_count=len(state.evaluation.metrics),
            )
            overall_passed = state.evaluation.overall_passed
            metric_count = len(state.evaluation.metrics)
        else:
            overall_passed = None
            metric_count = 0
        log_workflow_step(
            logger,
            step_number=STEP_EVALUATION[0],
            step_name=STEP_EVALUATION[1],
            phase="completed",
            agent=self.id,
            correlation_id=state.context.correlation_id,
            overall_passed=overall_passed,
            metric_count=metric_count,
            skipped=state.blocked or not self.enabled,
        )
        await ctx.send_message(state)


class FinalResponseExecutor(Executor):
    """Builds the final API response and writes audit/log events."""

    def __init__(self, audit_logger: AuditLogger):
        super().__init__(id="final-response-agent")
        self.audit_logger = audit_logger

    @handler
    async def run(self, state: OOSWorkflowState, ctx: WorkflowContext[Never, QueryResponse]) -> None:
        log_workflow_step(
            logger,
            step_number=STEP_FINAL_RESPONSE[0],
            step_name=STEP_FINAL_RESPONSE[1],
            phase="started",
            agent=self.id,
            correlation_id=state.context.correlation_id,
            blocked=state.blocked,
        )
        if state.risk_summary is not None:
            state.governance = GovernanceMetadata(
                human_review_required=state.risk_summary.risk_level == "high",
                policies_applied=sorted({finding.policy for finding in state.guardrail_findings}),
            )
            state.citations = [
                f"DOT {order.dot_number} | {order.oos_date} | {order.oos_reason}" for order in state.orders
            ]

        event_type = "query_blocked" if state.blocked else "query_completed"
        self.audit_logger.record(
            event_type,
            {
                "correlation_id": state.context.correlation_id,
                "risk_level": state.risk_summary.risk_level if state.risk_summary else None,
                "citations_count": len(state.citations),
                "evaluation_passed": state.evaluation.overall_passed if state.evaluation else None,
            },
        )
        log_agent_event(
            logger,
            event=event_type,
            agent=self.id,
            correlation_id=state.context.correlation_id,
            citations_count=len(state.citations),
            blocked=state.blocked,
        )
        log_workflow_step(
            logger,
            step_number=STEP_FINAL_RESPONSE[0],
            step_name=STEP_FINAL_RESPONSE[1],
            phase="completed",
            agent=self.id,
            correlation_id=state.context.correlation_id,
            citations_count=len(state.citations),
            blocked=state.blocked,
        )
        await ctx.yield_output(state.to_response())
