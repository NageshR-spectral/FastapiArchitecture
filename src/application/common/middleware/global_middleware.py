"""
Pure ASGI middleware for request lifecycle tracking.

Why pure ASGI instead of BaseHTTPMiddleware:
  - BaseHTTPMiddleware has a known Starlette issue where it buffers the entire
    request/response body into memory when wrapping async generators.
  - This breaks StreamingResponse, causes high memory usage under load, and
    adds latency for every response.
  - Pure ASGI middleware wraps the `send` callable directly, so the body bytes
    flow through without any buffering — zero overhead on streaming responses.
"""

import time
import uuid
import json
import logging
from starlette.types import ASGIApp, Receive, Scope, Send

logger = logging.getLogger(__name__)


class RequestLifecycleMiddleware:
    """
    Production-grade pure ASGI middleware (replaces BaseHTTPMiddleware).

    Responsibilities:
      1. Generate a Correlation ID (UUID) for every request.
      2. Log the incoming request method + path.
      3. Inject X-Correlation-Id and X-Process-Time into response headers.
      4. Log the response status code and duration.
      5. Catch unhandled exceptions and return a structured 500 JSON response
         without leaking internal stack traces to the client.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        # Only intercept HTTP — pass WebSocket/lifespan events through untouched
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        # ── 1. Setup ────────────────────────────────────────────────────────
        correlation_id = str(uuid.uuid4())

        # Attach to scope so any downstream handler can read it via:
        #   request.scope["state"]["correlation_id"]
        scope.setdefault("state", {})
        scope["state"]["correlation_id"] = correlation_id

        start_time = time.perf_counter()
        path   = scope.get("path", "")
        method = scope.get("method", "")

        # ── 2. Log incoming request ─────────────────────────────────────────
        logger.info("[%s] → %s %s", correlation_id, method, path)

        # ── 3. Wrap `send` to inject headers without buffering the body ──────
        response_info: dict = {"status": 500, "headers_sent": False}

        async def wrapped_send(message: dict) -> None:
            if message["type"] == "http.response.start":
                response_info["status"] = message.get("status", 500)
                response_info["headers_sent"] = True

                duration = time.perf_counter() - start_time

                # Append custom headers to the outgoing response (bytes pairs)
                headers: list = list(message.get("headers", []))
                headers.append((b"x-correlation-id", correlation_id.encode()))
                headers.append((b"x-process-time",   f"{duration:.4f}s".encode()))
                message = {**message, "headers": headers}

            await send(message)

        # ── 4. Execute the application ──────────────────────────────────────
        try:
            await self.app(scope, receive, wrapped_send)

            duration    = time.perf_counter() - start_time
            status_code = response_info["status"]
            logger.info(
                "[%s] ← %s %s | %d | %.4fs",
                correlation_id, method, path, status_code, duration,
            )

        except Exception:
            # ── 5. Global 500 handler — structured error, no stack trace leak ─
            duration = time.perf_counter() - start_time
            logger.error(
                "[%s] UNHANDLED EXCEPTION %s %s | %.4fs",
                correlation_id, method, path, duration,
                exc_info=True,
            )

            # Only send a 500 if the response headers haven't been sent yet.
            # Once headers are on the wire we cannot change the status code.
            if not response_info["headers_sent"]:
                error_body = json.dumps({
                    "error":          "internal_server_error",
                    "message":        "An unexpected error occurred. Please try again.",
                    "correlation_id": correlation_id,
                }).encode("utf-8")

                await send({
                    "type":    "http.response.start",
                    "status":  500,
                    "headers": [
                        (b"content-type",     b"application/json"),
                        (b"content-length",   str(len(error_body)).encode()),
                        (b"x-correlation-id", correlation_id.encode()),
                    ],
                })
                await send({
                    "type": "http.response.body",
                    "body": error_body,
                })
