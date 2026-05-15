"""
Integration skeleton — task repository against a real Postgres (WS-6).

This file is **skipped** unless `RUN_INTEGRATION=1` is set, because it needs:
  - Docker running locally (testcontainers spins up postgres:16-alpine).
  - Alembic migrations applied to create the `tasks` table (lands in WS-2).

The happy-path real repository test is left as a TODO — this file establishes
the skip pattern + fixture shape so future tests can plug in.
"""
from __future__ import annotations

import os

import pytest

# Module-level skip: collect-but-don't-run when RUN_INTEGRATION is unset.
pytestmark = pytest.mark.skipif(
    not os.getenv("RUN_INTEGRATION"),
    reason="integration tests need RUN_INTEGRATION=1 and a running Docker daemon",
)


@pytest.fixture(scope="module")
def pg_container():
    """
    Spin up a Postgres container for the module.

    Yields the running container object; tests can read `.get_connection_url()`
    off it to build an async SQLAlchemy URL.
    """
    try:
        from testcontainers.postgres import PostgresContainer  # type: ignore[import-not-found]
    except ImportError:  # pragma: no cover
        pytest.skip("testcontainers[postgres] not installed")

    with PostgresContainer("postgres:16-alpine") as pg:
        yield pg


@pytest.mark.asyncio
async def test_placeholder_container_starts(pg_container) -> None:
    """
    Smoke check: the Postgres container boots and hands out a URL.

    Replace this with real add/get/update/delete coverage once the tasks
    migration lands in WS-2. The goal here is to prove the plumbing works,
    not the repository behavior.
    """
    url = pg_container.get_connection_url()
    assert url.startswith("postgresql"), f"unexpected url: {url}"
    # A real repository test will:
    #   1) convert to async URL (postgresql+asyncpg://...)
    #   2) run alembic upgrade head
    #   3) instantiate the real TaskRepository
    #   4) exercise add() → get_by_id() → update() → delete()
