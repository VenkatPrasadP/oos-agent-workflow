"""Socrata SODA3 client for the DOT OOS public REST API."""

from __future__ import annotations

from datetime import date
from typing import Any

import httpx

from oos_agents.models import OOSOrder, RetrievedOrder


class SocrataOOSClient:
    """REST client for the public FMCSA OOS orders Socrata endpoint."""

    def __init__(
        self,
        endpoint: str,
        app_token: str | None = None,
        require_app_token: bool = False,
        default_limit: int = 100,
        timeout_seconds: float = 30.0,
        client: httpx.Client | None = None,
    ):
        if require_app_token and not app_token:
            raise ValueError("SOCRATA_APP_TOKEN is required when SOCRATA_REQUIRE_APP_TOKEN=true")
        self.endpoint = endpoint
        self.app_token = app_token
        self.default_limit = default_limit
        self._client = client or httpx.Client(timeout=timeout_seconds)

    def lookup_dot(self, dot_number: str) -> list[OOSOrder]:
        """Fetch source-of-record orders for a specific DOT number."""
        rows = self._query(
            soql=(
                "SELECT dot_number, legal_name, dba_name, oos_date, oos_reason, status, rescind_date "
                f"WHERE dot_number = '{self._escape_soql(str(dot_number).strip())}' "
                "ORDER BY oos_date DESC"
            ),
            limit=self.default_limit,
        )
        return [self._row_to_order(row) for row in rows]

    def search(self, query: str, top_k: int = 8) -> list[RetrievedOrder]:
        # The public API is the source-of-record fetch. We keep semantic/vector retrieval
        # in Azure AI Search as the scalable RAG path, while this endpoint supports
        # precise DOT lookups and simple text filters for the assessment workflow.
        if self._is_recent_oos_query(query):
            orders = self.recent(limit=top_k)
            return [
                RetrievedOrder(order=order, score=float(top_k - index), source="socrata_api_recent")
                for index, order in enumerate(orders)
            ]

        words = [word.strip() for word in query.split() if len(word.strip()) >= 3]
        text_filter = " OR ".join(
            f"lower(legal_name) like '%{self._escape_soql(word.lower())}%'"
            for word in words[:4]
            if not word.isdigit()
        )
        where_clause = f" WHERE {text_filter}" if text_filter else ""
        rows = self._query(
            soql=(
                "SELECT dot_number, legal_name, dba_name, oos_date, oos_reason, status, rescind_date"
                f"{where_clause} ORDER BY oos_date DESC"
            ),
            limit=top_k,
        )
        return [
            RetrievedOrder(order=self._row_to_order(row), score=float(top_k - index), source="socrata_api")
            for index, row in enumerate(rows)
        ]

    def recent(self, limit: int | None = None) -> list[OOSOrder]:
        """Fetch the most recent OOS rows for ingestion or smoke checks."""
        rows = self._query(
            soql=(
                "SELECT dot_number, legal_name, dba_name, oos_date, oos_reason, status, rescind_date "
                "ORDER BY oos_date DESC"
            ),
            limit=limit or self.default_limit,
        )
        return [self._row_to_order(row) for row in rows]

    def _query(
        self,
        *,
        soql: str,
        limit: int,
    ) -> list[dict[str, Any]]:
        """Send a SODA3 query request and normalize supported response shapes."""
        headers = {"Accept": "application/json", "Content-Type": "application/json"}
        if self.app_token:
            headers["X-App-Token"] = self.app_token

        payload: dict[str, Any] = {
            "query": soql,
            "page": {"pageNumber": 1, "pageSize": limit},
            "includeSynthetic": False,
        }

        response = self._client.post(self.endpoint, headers=headers, json=payload)
        response.raise_for_status()
        data = response.json()
        if isinstance(data, dict) and "data" in data:
            return data["data"]
        if isinstance(data, list):
            return data
        raise ValueError("Unexpected Socrata API response shape")

    def _row_to_order(self, row: dict[str, Any]) -> OOSOrder:
        """Map Socrata field names into the shared OOSOrder model."""
        return OOSOrder.model_validate(
            {
                "DOT_NUMBER": row.get("dot_number") or row.get("DOT_NUMBER"),
                "LEGAL_NAME": row.get("legal_name") or row.get("LEGAL_NAME"),
                "DBA_NAME": row.get("dba_name") or row.get("DBA_NAME"),
                "OOS_DATE": self._parse_date(row.get("oos_date") or row.get("OOS_DATE")),
                "OOS_REASON": row.get("oos_reason") or row.get("OOS_REASON"),
                "STATUS": row.get("status") or row.get("STATUS"),
                "RESCIND_DATE": self._parse_date(row.get("rescind_date") or row.get("RESCIND_DATE")),
            }
        )

    @staticmethod
    def _parse_date(value: Any) -> date | None:
        if value in (None, ""):
            return None
        if isinstance(value, date):
            return value
        return date.fromisoformat(str(value).replace("Z", "").split("T")[0])

    @staticmethod
    def _escape_soql(value: str) -> str:
        return value.replace("'", "''")

    @staticmethod
    def _is_recent_oos_query(query: str) -> bool:
        normalized = query.lower()
        recent_terms = ("recent", "recently", "latest", "newest")
        oos_terms = ("out of service", "oos")
        return any(term in normalized for term in recent_terms) and any(term in normalized for term in oos_terms)
