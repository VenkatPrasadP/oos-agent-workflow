"""FastAPI boundary for the OOS agent workflow.

Routes stay intentionally thin: request validation, structured logging, and delegation
to the Microsoft Agent Framework workflow or tool router.
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from oos_agents.agents.retrieval_agent import RetrievalAgent
from oos_agents.agents.risk_agent import RiskAgent
from oos_agents.config import get_settings
from oos_agents.container import build_ingestion_agent, build_oos_workflow, build_retriever, build_store
from oos_agents.context import RequestContext
from oos_agents.mcp.tools import MCPToolRouter, ToolCall
from oos_agents.models import QueryRequest, QueryResponse
from oos_agents.observability.logging import configure_logging, get_logger, log_agent_event

app = FastAPI(title="OOS Agent Workflow", version="0.1.0")
settings = get_settings()
configure_logging(log_level=settings.log_level, log_file_path=settings.log_file_path)
logger = get_logger(__name__)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def root() -> dict[str, str]:
    """Lightweight root endpoint for Azure App Service warmup probes."""
    return {"status": "ok", "health": "/health", "docs": "/docs"}


@app.get("/agents")
def agents() -> dict[str, object]:
    log_agent_event(logger, event="api_agents_requested", agent="fastapi")
    return {
        "orchestration": "microsoft_agent_framework_workflow",
        "runtime": get_settings().agent_runtime,
        "agents": [
            {
                "name": "input_guardrail_agent",
                "role": "MAF Executor that validates and sanitizes input before retrieval.",
            },
            {
                "name": "retrieval_agent",
                "role": "MAF Executor that retrieves records from Socrata, Azure AI Search, or local CSV.",
            },
            {
                "name": "risk_agent",
                "role": "MAF Executor that computes deterministic compliance risk signals.",
            },
            {
                "name": "rag_agent",
                "role": "MAF Agent invoked by the RAG Executor for grounded answer generation.",
            },
            {
                "name": "evaluation_agent",
                "role": "MAF Executor that evaluates groundedness, citations, and relevance.",
            },
        ],
    }


@app.get("/health")
def health() -> dict[str, object]:
    settings = get_settings()
    azure_openai_configured = bool(settings.azure_openai_endpoint and settings.azure_openai_api_key)
    azure_search_configured = bool(settings.azure_search_endpoint and settings.azure_search_api_key)
    log_agent_event(
        logger,
        event="api_health_requested",
        agent="fastapi",
        data_source=settings.data_source,
        azure_openai_configured=azure_openai_configured,
        azure_search_configured=azure_search_configured,
    )
    return {
        "status": "ok",
        "app": settings.app_name,
        "environment": settings.app_env,
        "runtime": settings.agent_runtime,
        "data_source": {
            "mode": settings.data_source,
            "socrata_endpoint": settings.socrata_api_endpoint,
            "socrata_app_token_configured": bool(settings.socrata_app_token),
            "socrata_app_token_required": settings.socrata_require_app_token,
        },
        "azure_search": {
            "enabled": settings.use_azure_search,
            "configured": azure_search_configured,
            "index": settings.azure_search_index,
        },
        "azure_openai": {
            "enabled": settings.use_azure_openai,
            "required": settings.require_azure_openai,
            "configured": azure_openai_configured,
            "chat_deployment": settings.azure_openai_chat_deployment,
        },
        "guardrails": settings.enable_guardrails,
        "evaluation": settings.enable_evaluation,
    }


@app.get("/governance")
def governance() -> dict[str, object]:
    log_agent_event(logger, event="api_governance_requested", agent="fastapi")
    return {
        "responsible_ai": {
            "purpose": "Decision support for public regulatory out-of-service order analysis.",
            "limitations": [
                "Does not provide legal advice.",
                "Does not infer facts outside retrieved records.",
                "High-risk findings should receive human review.",
            ],
            "controls": [
                "Prompt-injection blocking",
                "Sensitive-data redaction",
                "Grounded answer policy",
                "Citations and trace for every query",
                "Deterministic risk scoring",
                "Audit logging",
                "Automated evaluation scorecard",
            ],
        }
    }


@app.get("/evaluation/criteria")
def evaluation_criteria() -> dict[str, object]:
    log_agent_event(logger, event="api_evaluation_criteria_requested", agent="fastapi")
    return {
        "metrics": [
            {"name": "groundedness", "threshold": 0.34},
            {"name": "citation_coverage", "threshold": 0.8},
            {"name": "answer_relevance", "threshold": 0.15},
        ]
    }


@app.post("/ingest")
def ingest() -> dict[str, object]:
    log_agent_event(logger, event="api_ingest_started", agent="fastapi")
    result = build_ingestion_agent().validate_dataset()
    log_agent_event(
        logger,
        event="api_ingest_completed",
        agent="fastapi",
        row_count=result.get("dataset", {}).get("rows") if isinstance(result.get("dataset"), dict) else None,
    )
    return result


@app.get("/carriers/{dot_number}")
def get_carrier(dot_number: str) -> dict[str, object]:
    log_agent_event(logger, event="api_carrier_lookup_started", agent="fastapi", dot_number=dot_number)
    store = build_store()
    orders = store.by_dot(dot_number)
    if not orders:
        log_agent_event(logger, event="api_carrier_lookup_not_found", agent="fastapi", dot_number=dot_number)
        raise HTTPException(status_code=404, detail="DOT number not found")
    risk = RiskAgent().summarize(orders)
    log_agent_event(
        logger,
        event="api_carrier_lookup_completed",
        agent="fastapi",
        dot_number=dot_number,
        order_count=len(orders),
        risk_level=risk.risk_level,
    )
    return {
        "dot_number": dot_number,
        "orders": [order.model_dump(mode="json") for order in orders],
        "risk": risk.model_dump(mode="json"),
    }


@app.post("/query", response_model=QueryResponse)
async def query(request: QueryRequest) -> QueryResponse:
    context = RequestContext(user_id=request.user_id, tenant_id=request.tenant_id)
    log_agent_event(
        logger,
        event="api_query_received",
        agent="fastapi",
        correlation_id=context.correlation_id,
        flow="oos_query",
        top_k=request.top_k,
    )
    try:
        response = await build_oos_workflow().run_query(
            question=request.question,
            top_k=request.top_k,
            context=context,
        )
    except Exception:
        logger.exception(
            "api_query_failed",
            extra={
                "event": "api_query_failed",
                "agent": "fastapi",
                "correlation_id": context.correlation_id,
                "flow": "oos_query",
            },
        )
        raise
    log_agent_event(
        logger,
        event="api_query_completed",
        agent="fastapi",
        correlation_id=context.correlation_id,
        flow="oos_query",
        citations_count=len(response.citations),
    )
    return response


@app.get("/mcp/tools")
def list_mcp_tools() -> dict[str, object]:
    log_agent_event(logger, event="api_mcp_tools_requested", agent="fastapi")
    router = MCPToolRouter(RetrievalAgent(build_retriever()), RiskAgent())
    return {"tools": router.list_tools()}


@app.post("/mcp/tools/call")
def call_mcp_tool(tool_call: ToolCall) -> dict[str, object]:
    log_agent_event(logger, event="api_mcp_tool_call_received", agent="fastapi", tool_name=tool_call.name)
    router = MCPToolRouter(RetrievalAgent(build_retriever()), RiskAgent())
    try:
        result = router.call(tool_call)
        log_agent_event(logger, event="api_mcp_tool_call_completed", agent="fastapi", tool_name=tool_call.name)
        return result
    except KeyError as exc:
        log_agent_event(logger, event="api_mcp_tool_call_bad_request", agent="fastapi", tool_name=tool_call.name)
        raise HTTPException(status_code=400, detail=f"Missing argument: {exc}") from exc
    except ValueError as exc:
        log_agent_event(logger, event="api_mcp_tool_call_not_found", agent="fastapi", tool_name=tool_call.name)
        raise HTTPException(status_code=404, detail=str(exc)) from exc
