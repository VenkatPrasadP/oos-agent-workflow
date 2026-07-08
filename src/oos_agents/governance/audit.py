"""Append-only audit logging for governance and review events."""

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


class AuditLogger:
    """Writes JSONL audit events without blocking the workflow design."""

    def __init__(self, enabled: bool = True, path: Path | None = None):
        self.enabled = enabled
        self.path = path

    def record(self, event_type: str, payload: dict[str, Any]) -> None:
        if not self.enabled:
            return
        event = {
            "timestamp": datetime.now(UTC).isoformat(),
            "event_type": event_type,
            "payload": payload,
        }
        if self.path:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(event, default=str) + "\n")
