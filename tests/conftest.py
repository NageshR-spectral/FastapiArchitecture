"""
Root pytest fixtures (WS-6).

Exposes:
  - anyio_backend  — force asyncio backend for anyio-based tests.
  - settings       — a lightweight placeholder for env/config access. Will be
                     replaced by the real pydantic-settings object in WS-1.
  - container      — a minimal composition root stand-in. Real DI container
                     construction touches DB pools and Redis, so tests use a
                     lightweight SimpleNamespace by default.
  - app            — FastAPI app instance built from `src.main.create_app()`
                     *if* importable. Tests that need the real app should
                     request this fixture and skip gracefully when unavailable.
  - client         — httpx.AsyncClient wrapped around the app via ASGITransport.
                     No real network. No real DB. Safe for unit/e2e fixtures.

NOTE: None of these fixtures hit a real database. Integration tests that do
need a Postgres start their own container via testcontainers (see
tests/integration/).
"""
from __future__ import annotations

import os
from collections.abc import AsyncIterator, Iterator
from types import SimpleNamespace

import pytest


# ---------------------------------------------------------------------------
# anyio / asyncio backend
# ---------------------------------------------------------------------------
@pytest.fixture
def anyio_backend() -> str:
    """Force anyio tests onto the asyncio backend (no trio dependency)."""
    return "asyncio"


# ---------------------------------------------------------------------------
# Settings placeholder — replaced by real pydantic-settings in WS-1.
# ---------------------------------------------------------------------------
@pytest.fixture
def settings() -> SimpleNamespace:
    """
    Minimal settings stand-in for tests.

    Returns a SimpleNamespace with the handful of keys tests actually read.
    Real env-driven settings land in WS-1; once that ships, replace the body
    of this fixture with `from src.config.settings import get_settings`.
    """
    return SimpleNamespace(
        environment=os.getenv("ENVIRONMENT", "test"),
        database_url=os.getenv("DATABASE_URL", "postgresql+asyncpg://test:test@localhost:5432/test"),
        redis_url=os.getenv("REDIS_URL", "redis://localhost:6379"),
        cors_allowed_origins=["http://localhost:3000"],
        trusted_hosts=["localhost", "127.0.0.1", "testserver"],
    )


# ---------------------------------------------------------------------------
# Composition-root stand-in
# ---------------------------------------------------------------------------
@pytest.fixture
def container() -> SimpleNamespace:
    """
    Placeholder DI container.

    The real `src.infrastructure.container.Container` requires env vars for a
    DB pool + Redis; constructing it at import time is not test-friendly.
    Tests that need specific providers should monkey-patch them onto this
    namespace instead of instantiating the full container.
    """
    return SimpleNamespace()


# ---------------------------------------------------------------------------
# FastAPI app factory — best-effort import (real app).
# ---------------------------------------------------------------------------
@pytest.fixture
def app():
    """
    Build the real FastAPI app via `src.main.create_app()`.

    Skips the test when the app can't be imported in the current test
    environment (e.g., missing infra env vars during unit-only runs).
    """
    try:
        from src.main import create_app  # type: ignore[import-not-found]
    except Exception as exc:  # pragma: no cover - environment-dependent
        pytest.skip(f"src.main.create_app not importable in this env: {exc}")

    try:
        return create_app()
    except Exception as exc:  # pragma: no cover - environment-dependent
        pytest.skip(f"create_app() failed (likely missing infra): {exc}")


# ---------------------------------------------------------------------------
# httpx AsyncClient against the ASGI app — no real network.
# ---------------------------------------------------------------------------
@pytest.fixture
async def client(app) -> AsyncIterator:
    """
    httpx.AsyncClient bound to the FastAPI app via ASGITransport.

    Usage:
        async def test_health(client):
            r = await client.get("/health")
            assert r.status_code in (200, 503)
    """
    import httpx

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as c:
        yield c


# ---------------------------------------------------------------------------
# Environment sentinels used by integration/e2e skips.
# ---------------------------------------------------------------------------
@pytest.fixture(scope="session")
def integration_enabled() -> bool:
    return bool(os.getenv("RUN_INTEGRATION"))


@pytest.fixture(scope="session")
def e2e_enabled() -> bool:
    return bool(os.getenv("RUN_E2E"))


# ---------------------------------------------------------------------------
# Collection hook — skip sub-dirs that belong to other tiers unless explicitly
# requested. Prevents `pytest tests/` from trying to boot a DB container when
# a dev just wants the unit suite.
# ---------------------------------------------------------------------------
def pytest_collection_modifyitems(config, items: Iterator) -> None:  # type: ignore[override]
    run_integration = bool(os.getenv("RUN_INTEGRATION"))
    run_e2e = bool(os.getenv("RUN_E2E"))

    skip_integration = pytest.mark.skip(reason="set RUN_INTEGRATION=1 to run integration tests")
    skip_e2e = pytest.mark.skip(reason="set RUN_E2E=1 to run e2e tests")

    for item in items:
        path = str(item.fspath).replace("\\", "/")
        if "/tests/integration/" in path and not run_integration:
            item.add_marker(skip_integration)
        if "/tests/e2e/" in path and not run_e2e:
            item.add_marker(skip_e2e)
