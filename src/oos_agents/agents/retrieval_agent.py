"""Thin agent wrapper around the configured retrieval backend."""

from oos_agents.models import OOSOrder, RetrievedOrder
from oos_agents.services.retrieval import OrderRetriever


class RetrievalAgent:
    """Provides a stable agent-facing API for DOT lookup and search."""

    name = "retrieval_agent"

    def __init__(self, retriever: OrderRetriever):
        self.retriever = retriever

    def lookup_dot(self, dot_number: str) -> list[OOSOrder]:
        return self.retriever.lookup_dot(dot_number)

    def search(self, query: str, top_k: int) -> list[RetrievedOrder]:
        return self.retriever.search(query=query, top_k=top_k)
