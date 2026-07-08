"""Local CSV-backed order store used for offline demos and tests."""

import csv
from collections import Counter
from pathlib import Path

from pydantic import ValidationError

from oos_agents.models import OOSOrder, RetrievedOrder


class LocalOOSStore:
    """Loads and searches the provided OOS CSV with a small in-memory cache."""

    def __init__(self, data_path: Path):
        self.data_path = data_path
        self._orders: list[OOSOrder] | None = None

    def load(self) -> list[OOSOrder]:
        """Load and validate CSV rows once per process."""
        if self._orders is not None:
            return self._orders

        orders: list[OOSOrder] = []
        with self.data_path.open(newline="", encoding="utf-8-sig") as handle:
            for line_number, row in enumerate(csv.DictReader(handle), start=2):
                row = {key: (value or None) for key, value in row.items()}
                try:
                    orders.append(OOSOrder.model_validate(row))
                except ValidationError as exc:
                    raise ValueError(f"Invalid row at CSV line {line_number}: {exc}") from exc

        self._orders = orders
        return orders

    def by_dot(self, dot_number: str) -> list[OOSOrder]:
        dot = str(dot_number).strip()
        return [order for order in self.load() if order.dot_number == dot]

    def lookup_dot(self, dot_number: str) -> list[OOSOrder]:
        return self.by_dot(dot_number)

    def search(self, query: str, top_k: int = 8) -> list[RetrievedOrder]:
        """Simple lexical fallback search for local/offline mode."""
        terms = [term.lower() for term in query.replace(",", " ").split() if term.strip()]
        if not terms:
            return []

        retrieved: list[RetrievedOrder] = []
        for order in self.load():
            text = order.searchable_text.lower()
            score = sum(text.count(term) for term in terms)
            if order.dot_number in terms:
                score += 4
            if score:
                retrieved.append(RetrievedOrder(order=order, score=float(score)))

        retrieved.sort(key=lambda item: (item.score, item.order.oos_date), reverse=True)
        return retrieved[:top_k]

    def stats(self) -> dict[str, object]:
        """Return basic profile information for ingestion validation."""
        orders = self.load()
        return {
            "rows": len(orders),
            "status_counts": Counter(order.status.value for order in orders),
            "reason_counts": Counter(order.oos_reason for order in orders).most_common(10),
            "date_range": {
                "min": min(order.oos_date for order in orders).isoformat(),
                "max": max(order.oos_date for order in orders).isoformat(),
            },
        }
