"""Retrieval protocol shared by Socrata, Azure AI Search, and CSV stores."""

from typing import Protocol

from oos_agents.models import OOSOrder, RetrievedOrder


class OrderRetriever(Protocol):
    def lookup_dot(self, dot_number: str) -> list[OOSOrder]:
        """Return all orders for a DOT number."""

    def search(self, query: str, top_k: int = 8) -> list[RetrievedOrder]:
        """Return ranked candidate records for a natural-language query."""
