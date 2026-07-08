"""OpenTelemetry helpers used by workflow executors."""

from contextlib import contextmanager
from typing import Iterator

from opentelemetry import trace


tracer = trace.get_tracer("oos_agents")


@contextmanager
def agent_span(name: str, **attributes: object) -> Iterator[None]:
    """Create a named span and attach simple stringified attributes."""
    with tracer.start_as_current_span(name) as span:
        for key, value in attributes.items():
            span.set_attribute(key, str(value))
        yield
