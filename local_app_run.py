"""
Local development / single-node production server launcher.

For true production deployments use the Dockerfile CMD (Gunicorn + UvicornWorker).
Use this script for:
  - Local development (APP_ENV=development → single worker + hot-reload)
  - Single-machine deployments where Gunicorn is not available

Performance switches (auto-detected if packages are installed):
  loop="uvloop"        — C-based asyncio replacement; ~2× throughput vs stdlib.
  http="httptools"     — C HTTP parser; faster than h11.
Both packages are in requirements.txt so they are always available in Docker.
"""

import os
import uvicorn
import multiprocessing
import importlib.util

from src.application.common.utilities.logging_config import logger


def _has_package(name: str) -> bool:
    """Return True if the package is importable (installed)."""
    return importlib.util.find_spec(name) is not None


def get_worker_count() -> int:
    """
    Optimal worker count for async (IO-bound) FastAPI:
      1 worker per vCPU — async workers are not CPU-bound.
    Override with SERVER_WORKERS env var for fine-grained control.
    Production Gunicorn rule: (2 × vCPU) + 1 for sync; 1 × vCPU for async.
    """
    try:
        cores = multiprocessing.cpu_count()
        print(f"Detected {cores} CPU cores; using {cores} workers.")
        return int(os.getenv("SERVER_WORKERS", cores))
    except Exception:
        return 2  # Safe fallback


def run_server() -> None:
    HOST   = os.getenv("SERVER_HOST", "0.0.0.0")
    PORT   = int(os.getenv("SERVER_PORT", "5000"))
    ENV    = os.getenv("APP_ENV", "production")
    IS_DEV = ENV.lower() == "development"

    WORKERS  = 1 if IS_DEV else get_worker_count()
    RELOAD   = IS_DEV     # Hot-reload ONLY in dev; causes memory leaks in prod

    # Use high-performance C extensions if available
    LOOP = "uvloop"    if _has_package("uvloop")    else "asyncio"
    HTTP = "httptools" if _has_package("httptools") else "auto"

    logger.info("Starting server | ENV=%s HOST=%s PORT=%d WORKERS=%d loop=%s http=%s",
                ENV, HOST, PORT, WORKERS, LOOP, HTTP)

    uvicorn.run(
        "src.main:create_app",
        host=HOST,
        port=PORT,
        # workers=WORKERS,
        factory=True,           # Each worker calls create_app() independently
        # loop=LOOP,              # uvloop for ~2× throughput; falls back to asyncio
        # http=HTTP,              # httptools for faster HTTP parsing
        # log_level="debug" if IS_DEV else "info",
        # reload=RELOAD,          # Hot-reload only in development
        # timeout_keep_alive=5,   # Close idle connections after 5 s (reduces fd pressure)
        # proxy_headers=True,     # Trust X-Forwarded-For/Proto from load balancer / Nginx
        # forwarded_allow_ips="*",# Accept proxy headers from any upstream IP
        # access_log=IS_DEV,      # Disable Uvicorn access log in prod (Gunicorn handles it)
    )


if __name__ == "__main__":
    run_server()
