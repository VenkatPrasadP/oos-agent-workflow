"""Microsoft Agent Framework agent construction."""

from agent_framework import Agent
from agent_framework_openai import OpenAIChatClient

from oos_agents.config import Settings
from oos_agents.maf.clients import LocalGroundedChatClient


def _openai_client_kwargs(settings: Settings) -> dict[str, str]:
    """Build MAF OpenAI client kwargs for Azure OpenAI or Foundry v1 endpoints."""
    if not settings.azure_openai_endpoint or not settings.azure_openai_api_key:
        raise ValueError("Azure OpenAI endpoint and key are required")

    endpoint = settings.azure_openai_endpoint.rstrip("/")
    kwargs = {
        "model": settings.azure_openai_chat_deployment,
        "api_key": settings.azure_openai_api_key,
    }

    if "/openai/v1" in endpoint:
        # Foundry/OpenAI v1-compatible endpoint. MAF/OpenAI SDK must not add api-version.
        base_url = endpoint.split("/openai/v1", 1)[0] + "/openai/v1"
        kwargs["base_url"] = base_url
    else:
        # Classic Azure OpenAI resource endpoint, e.g. https://name.openai.azure.com
        kwargs["azure_endpoint"] = endpoint
        kwargs["api_version"] = settings.azure_openai_api_version

    return kwargs


def build_rag_agent(settings: Settings) -> Agent:
    """Create the MAF RAG agent with Azure OpenAI or local offline client."""
    instructions = (
        "You are a transportation compliance decision-support agent. "
        "Use only retrieved evidence, cite DOT numbers, state uncertainty, "
        "and do not provide legal advice."
    )
    has_azure_openai = bool(settings.azure_openai_endpoint and settings.azure_openai_api_key)
    if settings.use_azure_openai and has_azure_openai:
        client = OpenAIChatClient(**_openai_client_kwargs(settings))
    elif settings.require_azure_openai:
        raise ValueError("Azure OpenAI is required but endpoint/key are not configured")
    else:
        client = LocalGroundedChatClient()

    return client.as_agent(
        id="rag-agent",
        name="rag_agent",
        description="Grounded OOS answer generation agent",
        instructions=instructions,
        default_options={"temperature": 0.1},
    )
