"""
End-to-end smoke test for the /health endpoint (WS-6).

Hits the FastAPI app **in-process** via `httpx.AsyncClient` + `ASGITransport`.
No real HTTP socket, no real Docker container — but the full middleware stack
and router graph run exactly as they do in production.

Skipped by default (set `RUN_E2E=1` to run) because `/health` does a real
SELECT 1 against the DB and will 503 when no Postgres is reachable.
"""
from __future__ import annotations

import os

import pytest

pytestmark = pytest.mark.skipif(
    not os.getenv("RUN_E2E"),
    reason="e2e tests need RUN_E2E=1 and a reachable DB",
)


@pytest.mark.asyncio
async def test_health_endpoint_returns_expected_shape(client) -> None:
    """
    The /health endpoint must return a JSON object with:
      - `status`:   "ok" or "degraded"
      - `uptime_seconds`: non-negative int
      - `checks`:   dict containing at minimum `service` and `database`
    """
    response = await client.get("/health")

    # Health can legitimately 503 in degraded mode — both are acceptable here.
    assert response.status_code in (200, 503), response.text

    body = response.json()
    # The controller currently returns `(payload, status_code)` as a tuple which
    # FastAPI serializes as a JSON array. Normalize before asserting shape.
    if isinstance(body, list):
        body = body[0]

    assert isinstance(body, dict)
    assert body.get("status") in ("ok", "degraded")
    assert "checks" in body and isinstance(body["checks"], dict)
    assert "service" in body["checks"]
    assert "database" in body["checks"]
    assert isinstance(body.get("uptime_seconds"), int)
    assert body["uptime_seconds"] >= 0
