"""
Production-grade logging configuration.

Design decisions:
  - JSON formatter: one structured object per line → parseable by any log
    aggregator (CloudWatch, Datadog, ELK, GCP Logging, Azure Monitor).
  - stdout ONLY: containers are ephemeral. Writing logs to a file loses them
    on pod/container restart and fills the ephemeral FS. The container runtime
    (Docker / k8s) routes stdout to your log aggregator.
  - No FileHandler — removed entirely.
  - TaskListHandler: in-memory, context-var-isolated buffer kept intact for
    request-scoped log capture used by existing task utilities.
  - Library silencing: azure, urllib3, openai, httpx produce noisy INFO output
    that is irrelevant in production; silenced to WARNING level.
"""

import logging
import sys
import json
from contextvars import ContextVar
from datetime import datetime, timezone

# ---------------------------------------------------------------------------
# Context-var log isolation (one list per async request / task)
# ---------------------------------------------------------------------------
task_log_list: ContextVar[list] = ContextVar("task_log_list", default=None)


# ---------------------------------------------------------------------------
# Handlers
# ---------------------------------------------------------------------------

class TaskListHandler(logging.Handler):
    """Pushes formatted log records into a ContextVar-bound list."""

    def emit(self, record: logging.LogRecord) -> None:
        log_list = task_log_list.get()
        if log_list is not None:
            log_list.append(self.format(record))


class JSONFormatter(logging.Formatter):
    """
    Formats every log record as a single-line JSON object.

    Sample output:
        {"timestamp":"2025-01-01T12:00:00.000000+00:00","level":"INFO",
         "logger":"APP","module":"main","line":42,"message":"Server started"}
    """

    def format(self, record: logging.LogRecord) -> str:
        log_obj: dict = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level":     record.levelname,
            "logger":    record.name,
            "module":    record.module,
            "line":      record.lineno,
            "message":   record.getMessage(),
        }
        if record.exc_info:
            log_obj["exception"] = self.formatException(record.exc_info)
        if record.stack_info:
            log_obj["stack_info"] = self.formatStack(record.stack_info)
        return json.dumps(log_obj, default=str)


# ---------------------------------------------------------------------------
# Bootstrap
# ---------------------------------------------------------------------------

class LoggingHandler:
    def __init__(self, level: int = logging.INFO) -> None:
        self.level = level
        json_formatter = JSONFormatter()

        # 1. stdout — cloud-native; captured by the Docker / k8s log driver
        stream_h = logging.StreamHandler(sys.stdout)
        stream_h.setFormatter(json_formatter)

        # 2. In-memory per-request capture (keeps existing task utilities working)
        list_h = TaskListHandler()
        list_h.setFormatter(json_formatter)

        root = logging.getLogger()
        root.setLevel(self.level)
        # Clear any handlers attached by previously imported libraries
        root.handlers = []
        root.addHandler(stream_h)
        root.addHandler(list_h)

        # --- Silence high-volume library loggers ---
        _noisy: list[str] = [
            "azure",
            "azure.core.pipeline.policies.http_logging_policy",
            "urllib3",
            "openai",
            "httpx",
        ]
        for name in _noisy:
            logging.getLogger(name).setLevel(logging.WARNING)

    def get_logger(self, name: str) -> logging.Logger:
        return logging.getLogger(name)


# Initialize once at module import — all subsequent imports reuse this instance
logging_handler = LoggingHandler()
logger = logging_handler.get_logger("APP")
