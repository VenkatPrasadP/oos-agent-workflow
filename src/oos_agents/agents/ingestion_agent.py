"""Dataset validation/profiling agent for the local CSV artifact."""

from oos_agents.store import LocalOOSStore


class IngestionAgent:
    """Profiles the local dataset before indexing or demo usage."""

    name = "ingestion_agent"

    def __init__(self, store: LocalOOSStore):
        self.store = store

    def validate_dataset(self) -> dict[str, object]:
        stats = self.store.stats()
        return {
            "agent": self.name,
            "status": "ready",
            "dataset": stats,
        }
