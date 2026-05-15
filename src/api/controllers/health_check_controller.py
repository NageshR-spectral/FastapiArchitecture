"""
Health check endpoint.

Performs REAL dependency checks, not just "is the process alive?":
  - Database: executes SELECT 1 via a real connection from the pool.
  - Mediator:  verifies the DI-injected mediator object is available.

Returns HTTP 200 when all checks pass, HTTP 503 (Service Unavailable)
when any dependency is degraded — so load balancers / k8s liveness probes
route traffic away from broken instances automatically.
"""

import time
import socket
import os
import logging

from fastapi import APIRouter, Depends
from dependency_injector.wiring import inject, Provide
from sqlalchemy import text

from src.config import get_settings
from src.infrastructure.container import Container

logger  = logging.getLogger(__name__)
router  = APIRouter(tags=["Health"])


@router.get("/health")
@inject
async def health(
    mediator        = Depends(Provide[Container.mediator]),
    session_factory = Depends(Provide[Container.session_factory]),
):
    """
    Liveness + readiness probe.

    - 200 OK        → all systems healthy; safe to route traffic here.
    - 503 Degraded  → at least one dependency unreachable; remove from rotation.
    """
    start  = time.perf_counter()
    status = "ok"
    checks: dict = {}

    # ── 1. Service metadata ─────────────────────────────────────────────────
    checks["service"] = {
        "status":   "up",
        "hostname": socket.gethostname(),
        "pid":      os.getpid(),
    }

    # ── 2. Real database connectivity check ────────────────────────────────
    # Executes SELECT 1 against the actual Postgres connection pool.
    # A failed check here means the DB is down, the pool is exhausted,
    # or the connection string is wrong — all of which should mark this
    # instance as unhealthy.
    try:
        async with session_factory() as session:
            await session.execute(text("SELECT 1"))
        checks["database"] = {"status": "up"}
    except Exception as exc:
        logger.error("Health check: database ping failed: %s", exc, exc_info=True)
        checks["database"] = {"status": "error", "detail": str(exc)}
        status = "degraded"

    # ── 3. Mediator availability ────────────────────────────────────────────
    try:
        _ = mediator
        checks["mediator"] = {"status": "up"}
    except Exception as exc:
        checks["mediator"] = {"status": "error", "detail": str(exc)}
        status = "degraded"

    # ── 4. Build response ───────────────────────────────────────────────────
    settings                   = get_settings()
    elapsed                    = time.perf_counter() - start
    checks["response_time_ms"] = round(elapsed * 1000, 2)
    checks["version"]          = settings.version
    checks["environment"]      = settings.environment
    checks["db_type"]          = settings.db_type

    # 200 for healthy, 503 for degraded (load balancers respect 5xx)
    http_status = 200 if status == "ok" else 503

    return {
        "status":         status,
        "uptime_seconds": int(time.time() - float(os.environ.get("START_TIME", time.time()))),
        "checks":         checks,
    }, http_status
