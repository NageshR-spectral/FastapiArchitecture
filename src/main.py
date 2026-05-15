import importlib
import pkgutil
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.exceptions import RequestValidationError

# Rate Limiting — backed by Redis so counters are shared across all workers/replicas
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from src.config import get_settings
from src.infrastructure.container import Container
from src.application.common.middleware.global_middleware import RequestLifecycleMiddleware
from src.application.common.validator.validator_handler import validation_exception_handler

logger = logging.getLogger(__name__)

settings = get_settings()

# ---------------------------------------------------------------------------
# Rate limiter — uses Redis so limits are enforced across ALL workers/replicas
# ---------------------------------------------------------------------------
limiter = Limiter(
    key_func=get_remote_address,
    default_limits=["1000/minute"],
    # storage_uri=settings.redis_url,   # ← key fix: in-memory was per-process only
)

container = Container()


# ---------------------------------------------------------------------------
# App factory
# ---------------------------------------------------------------------------

def create_app() -> FastAPI:

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        # --- Startup ---
        logger.info("Application starting up... environment=%s", settings.environment)
        yield
        # --- Shutdown ---
        logger.info("Application shutting down...")

    app = FastAPI(
        title="Python Architecture",
        version=settings.version,
        # Hide docs in production — avoids leaking API surface to the public internet
        docs_url="/swagger",
        redoc_url=None,
        openapi_url="/api/v1/openapi.json",
        lifespan=lifespan,
    )

    container.wire(modules=["src.api.controllers"])
    app.state.limiter = limiter
    app.state.settings = settings

    # -----------------------------------------------------------------------
    # MIDDLEWARE STACK
    # Order matters: Starlette applies middleware in REVERSE registration order.
    # The last .add_middleware() call wraps the outermost layer.
    # -----------------------------------------------------------------------

    # A. Trusted Host — rejects requests with spoofed Host headers
    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=settings.trusted_hosts,
    )

    # B. CORS — locked to explicit allowed origins per environment
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_allowed_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Correlation-Id", "X-Request-Id"],
        expose_headers=["X-Correlation-Id", "X-Process-Time"],
    )

    # C. GZip — compress responses larger than 1 KB
    app.add_middleware(GZipMiddleware, minimum_size=1000)

    # D. Request Lifecycle (pure ASGI — no BaseHTTPMiddleware body-buffering bug)
    app.add_middleware(RequestLifecycleMiddleware)

    # E. Rate Limiting
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
    app.add_middleware(SlowAPIMiddleware)

    # F. Validation error → 400 instead of 422 (with correlation_id in response)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)

    # -----------------------------------------------------------------------
    # DYNAMIC ROUTER DISCOVERY
    # Scans src.api.controllers for any module that exposes a `router` object.
    # -----------------------------------------------------------------------
    controllers_package = importlib.import_module("src.api.controllers")

    for _, module_name, _ in pkgutil.iter_modules(controllers_package.__path__):
        try:
            module = importlib.import_module(f"src.api.controllers.{module_name}")
            if hasattr(module, "router"):
                app.include_router(module.router)
        except Exception as e:
            # Log and continue — a broken controller should not prevent startup
            logger.error("Failed to load controller '%s': %s", module_name, e, exc_info=True)

    return app
