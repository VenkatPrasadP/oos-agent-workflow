"""Azure AI Search indexing helper for OOS orders."""

from datetime import date

from azure.core.credentials import AzureKeyCredential
from azure.search.documents import SearchClient

from oos_agents.config import Settings
from oos_agents.models import OOSOrder


def _date_time_offset(value: date | None) -> str | None:
    if value is None:
        return None
    return f"{value.isoformat()}T00:00:00Z"


class AzureSearchIndexer:
    """Uploads normalized OOS records into the configured Azure AI Search index."""

    def __init__(self, settings: Settings):
        if not settings.azure_search_endpoint or not settings.azure_search_api_key:
            raise ValueError("Azure Search endpoint and key are required when USE_AZURE_SEARCH=true")
        self.client = SearchClient(
            endpoint=settings.azure_search_endpoint,
            index_name=settings.azure_search_index,
            credential=AzureKeyCredential(settings.azure_search_api_key),
        )

    def upload_orders(self, orders: list[OOSOrder]) -> dict[str, int]:
        documents = [
            {
                "id": f"{order.dot_number}-{order.oos_date.isoformat()}-{index}",
                "dot_number": order.dot_number,
                "legal_name": order.legal_name,
                "dba_name": order.dba_name,
                "oos_date": _date_time_offset(order.oos_date),
                "oos_reason": order.oos_reason,
                "status": order.status.value,
                "rescind_date": _date_time_offset(order.rescind_date),
                "content": order.searchable_text,
            }
            for index, order in enumerate(orders)
        ]
        results = self.client.upload_documents(documents=documents)
        return {"uploaded": sum(1 for result in results if result.succeeded)}
