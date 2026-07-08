"""Request-scoped context shared across API, workflow, logs, and audit events."""

from dataclasses import dataclass, field
from datetime import UTC, datetime
from uuid import uuid4


@dataclass(frozen=True)
class RequestContext:
    """Immutable correlation metadata for a single request."""

    correlation_id: str = field(default_factory=lambda: str(uuid4()))
    user_id: str | None = None
    tenant_id: str | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
