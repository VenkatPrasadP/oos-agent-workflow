"""Dependency construction for the application.

The factories are cached so the API reuses data clients, workflow instances, and
loggers across requests instead of rebuilding them per call.
"""

from functools import lru_cache
from pathlib import Path

from oos_agents.agents.ingestion_agent import IngestionAgent
from oos_agents.azure.search_retriever import AzureSearchOrderRetriever
from oos_agents.config import get_settings
from oos_agents.governance.audit import AuditLogger
from oos_agents.maf.workflow import OOSAgentFrameworkWorkflow
from oos_agents.services.retrieval import OrderRetriever
from oos_agents.services.socrata_client import SocrataOOSClient
from oos_agents.store import LocalOOSStore


@lru_cache
def build_store() -> LocalOOSStore:
    """Build the local CSV store used for offline review and ingestion profiling."""
    settings = get_settings()
    return LocalOOSStore(settings.resolved_data_path)


@lru_cache
def build_retriever() -> OrderRetriever:
    """Select the active retrieval backend based on configuration."""
    settings = get_settings()
    if settings.use_azure_search:
        return AzureSearchOrderRetriever(settings)
    if settings.data_source == "socrata":
        return SocrataOOSClient(
            endpoint=settings.socrata_api_endpoint,
            app_token=settings.socrata_app_token,
            require_app_token=settings.socrata_require_app_token,
            default_limit=settings.socrata_default_limit,
        )
    return build_store()


@lru_cache
def build_audit_logger() -> AuditLogger:
    """Create the append-only audit logger for governance events."""
    settings = get_settings()
    return AuditLogger(
        enabled=settings.enable_audit_log,
        path=Path("logs") / "audit.jsonl" if settings.enable_audit_log else None,
    )


@lru_cache
def build_oos_workflow() -> OOSAgentFrameworkWorkflow:
    """Build the Microsoft Agent Framework workflow facade used by FastAPI."""
    return OOSAgentFrameworkWorkflow(
        settings=get_settings(),
        retriever=build_retriever(),
        audit_logger=build_audit_logger(),
    )


@lru_cache
def build_ingestion_agent() -> IngestionAgent:
    """Build the ingestion/profile agent for the local CSV artifact."""
    return IngestionAgent(build_store())
