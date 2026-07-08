"""Structured logging helpers for API, MCP, and agent workflow events."""

import json
import logging
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


RESERVED_LOG_RECORD_KEYS = set(logging.makeLogRecord({}).__dict__.keys())
SECRET_FIELD_HINTS = ("key", "token", "secret", "password", "credential")
INTERNAL_PACKAGE_PATH_MARKERS = (".venv", "site-packages", "dist-packages")


def _redact(value: Any, key: str | None = None) -> Any:
    if key and any(hint in key.lower() for hint in SECRET_FIELD_HINTS):
        return "[REDACTED]" if value else value
    if isinstance(value, dict):
        return {k: _redact(v, k) for k, v in value.items()}
    if isinstance(value, list):
        return [_redact(item) for item in value]
    return value


class StructuredJsonFormatter(logging.Formatter):
    """Formats log records as single-line JSON for local files and log collectors."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "source_file": record.pathname,
            "source_line": record.lineno,
            "source_function": record.funcName,
        }
        for key, value in record.__dict__.items():
            if key not in RESERVED_LOG_RECORD_KEYS and not key.startswith("_"):
                payload[key] = _redact(value, key)
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


class ApplicationLogFilter(logging.Filter):
    """Keep application logs readable by excluding virtualenv and package internals."""

    def filter(self, record: logging.LogRecord) -> bool:
        if record.name.startswith("oos_agents"):
            return True
        source_path = str(getattr(record, "pathname", "")).replace("\\", "/").lower()
        return not any(marker in source_path for marker in INTERNAL_PACKAGE_PATH_MARKERS)


def configure_logging(*, log_level: str = "INFO", log_file_path: Path | str | None = None) -> None:
    """Configure console and optional file logging for the process."""
    root = logging.getLogger()
    root.setLevel(getattr(logging, log_level.upper(), logging.INFO))
    root.handlers.clear()

    formatter = StructuredJsonFormatter()
    app_log_filter = ApplicationLogFilter()
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    console_handler.addFilter(app_log_filter)
    root.addHandler(console_handler)

    if log_file_path:
        path = Path(log_file_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(path, encoding="utf-8")
        file_handler.setFormatter(formatter)
        file_handler.addFilter(app_log_filter)
        root.addHandler(file_handler)


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)


def log_agent_event(
    logger: logging.Logger,
    *,
    event: str,
    agent: str,
    correlation_id: str | None = None,
    level: int = logging.INFO,
    flow: str | None = None,
    step_number: int | None = None,
    step_name: str | None = None,
    phase: str | None = None,
    stacklevel: int = 2,
    **details: Any,
) -> None:
    """Log a structured workflow/tool event with consistent contextual fields."""
    extra: dict[str, Any] = {
        "event": event,
        "agent": agent,
        "correlation_id": correlation_id,
        "details": _redact(details),
    }
    if flow is not None:
        extra["flow"] = flow
    if step_number is not None:
        extra["step_number"] = step_number
    if step_name is not None:
        extra["step_name"] = step_name
    if phase is not None:
        extra["phase"] = phase

    logger.log(
        level,
        event,
        extra=extra,
        # Attribute helper-based logs to the application call site, not this helper.
        stacklevel=stacklevel,
    )


def log_workflow_step(
    logger: logging.Logger,
    *,
    step_number: int,
    step_name: str,
    phase: str,
    agent: str,
    correlation_id: str | None,
    **details: Any,
) -> None:
    """Log a numbered runtime workflow step for readable demo and support traces."""
    log_agent_event(
        logger,
        event=f"workflow_step_{phase}",
        agent=agent,
        correlation_id=correlation_id,
        flow="oos_query",
        step_number=step_number,
        step_name=step_name,
        phase=phase,
        stacklevel=3,
        **details,
    )
