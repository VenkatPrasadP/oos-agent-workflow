"""MCP-style tool router exposed through FastAPI endpoints.

These tools perform real lookup/search/risk actions through the configured retriever.
They are HTTP-hosted for this PoC rather than a standalone MCP server process.
"""

from typing import Any

from pydantic import BaseModel, Field

from oos_agents.agents.retrieval_agent import RetrievalAgent
from oos_agents.agents.risk_agent import RiskAgent
from oos_agents.observability.logging import get_logger, log_agent_event


logger = get_logger(__name__)


class ToolCall(BaseModel):
    """Generic tool-call envelope accepted by `/mcp/tools/call`."""

    name: str
    arguments: dict[str, Any] = Field(default_factory=dict)


class MCPToolRouter:
    """Dispatches supported tool calls to retrieval and risk agents."""

    def __init__(self, retrieval_agent: RetrievalAgent, risk_agent: RiskAgent):
        self.retrieval_agent = retrieval_agent
        self.risk_agent = risk_agent

    def list_tools(self) -> list[dict[str, Any]]:
        return [
            {
                "name": "carrier.lookup",
                "description": "Return all out-of-service orders for a DOT number.",
                "input_schema": {"type": "object", "required": ["dot_number"]},
            },
            {
                "name": "carrier.search",
                "description": "Search out-of-service orders by natural language terms.",
                "input_schema": {"type": "object", "required": ["query"]},
            },
            {
                "name": "risk.summarize",
                "description": "Summarize compliance risk for a DOT number.",
                "input_schema": {"type": "object", "required": ["dot_number"]},
            },
        ]

    def call(self, tool_call: ToolCall) -> dict[str, Any]:
        log_agent_event(logger, event="mcp_tool_call_started", agent="mcp_router", tool_name=tool_call.name)
        args = tool_call.arguments
        if tool_call.name == "carrier.lookup":
            orders = self.retrieval_agent.lookup_dot(str(args["dot_number"]))
            log_agent_event(
                logger,
                event="mcp_tool_call_completed",
                agent="mcp_router",
                tool_name=tool_call.name,
                result_count=len(orders),
            )
            return {"orders": [order.model_dump(mode="json") for order in orders]}
        if tool_call.name == "carrier.search":
            results = self.retrieval_agent.search(str(args["query"]), int(args.get("top_k", 8)))
            log_agent_event(
                logger,
                event="mcp_tool_call_completed",
                agent="mcp_router",
                tool_name=tool_call.name,
                result_count=len(results),
            )
            return {"results": [result.model_dump(mode="json") for result in results]}
        if tool_call.name == "risk.summarize":
            orders = self.retrieval_agent.lookup_dot(str(args["dot_number"]))
            risk = self.risk_agent.summarize(orders)
            log_agent_event(
                logger,
                event="mcp_tool_call_completed",
                agent="mcp_router",
                tool_name=tool_call.name,
                result_count=len(orders),
                risk_level=risk.risk_level,
            )
            return {"risk": risk.model_dump(mode="json")}
        raise ValueError(f"Unknown MCP tool: {tool_call.name}")
