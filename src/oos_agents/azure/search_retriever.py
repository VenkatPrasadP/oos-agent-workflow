"""Azure AI Search retrieval backend for production RAG."""

from datetime import date
from typing import Any

from azure.core.credentials import AzureKeyCredential
from azure.search.documents import SearchClient

from oos_agents.config import Settings
from oos_agents.models import OOSOrder, RetrievedOrder


def _parse_date(value: Any) -> date | None:
    if value in (None, ""):
        return None
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value).replace("Z", "").split("T")[0])


class AzureSearchOrderRetriever:
    """Retrieves OOS records from Azure AI Search using keyword/semantic search."""

    def __init__(self, settings: Settings):
        if not settings.azure_search_endpoint or not settings.azure_search_api_key:
            raise ValueError("Azure Search endpoint and key are required when USE_AZURE_SEARCH=true")
        self.client = SearchClient(
            endpoint=settings.azure_search_endpoint,
            index_name=settings.azure_search_index,
            credential=AzureKeyCredential(settings.azure_search_api_key),
        )

    def lookup_dot(self, dot_number: str) -> list[OOSOrder]:
        results = self.client.search(
            search_text="*",
            filter=f"dot_number eq '{dot_number}'",
            top=1000,
        )
        return [self._to_order(result) for result in results]

    def search(self, query: str, top_k: int = 8) -> list[RetrievedOrder]:
        results = self.client.search(search_text=query, top=top_k, query_type="semantic")
        retrieved: list[RetrievedOrder] = []
        for result in results:
            order = self._to_order(result)
            score = float(result.get("@search.score", 0.0) or 0.0)
            retrieved.append(RetrievedOrder(order=order, score=score, source="azure_ai_search"))
        return retrieved

    def _to_order(self, document: dict[str, Any]) -> OOSOrder:
        return OOSOrder.model_validate(
            {
                "DOT_NUMBER": document["dot_number"],
                "LEGAL_NAME": document["legal_name"],
                "DBA_NAME": document.get("dba_name"),
                "OOS_DATE": _parse_date(document["oos_date"]),
                "OOS_REASON": document["oos_reason"],
                "STATUS": document["status"],
                "RESCIND_DATE": _parse_date(document.get("rescind_date")),
            }
        )
