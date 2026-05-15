# CLAUDE.md — FastAPI Production-Grade Architecture

This file orients Claude Code on **what this repo is, how to work in it, and what must be preserved vs. what is being transformed**.

The repo is a FastAPI **skeleton** that will be evolved into a **scalable, production-grade Python backend** that maps to what modern engineering orgs (Stripe/Netflix/Uber-class shops) actually ship: clean architecture + CQRS + DI + strong operational posture (observability, resilience, security, testability, automation).

---

## 1. Mental model

The codebase follows **Clean / Hexagonal Architecture** with CQRS. Respect layer boundaries strictly — this is the #1 invariant.

```
src/
├─ api/              ← FastAPI controllers (HTTP adapter). Thin. Depends inward only.
│  ├─ controllers/   ← One router per resource. Auto-discovered from main.py.
│  └─ service/       ← Long-running service orchestrators (e.g., schedulers).
│
├─ application/      ← Use cases. Orchestration. No framework coupling.
│  ├─ {domain}/
│  │  ├─ commands/   ← Write intents → state changes. Mediator request + Handler.
│  │  └─ queries/    ← Read intents → return DTOs. Mediator request + Handler.
│  └─ common/
│     ├─ interfaces/ ← Abstract ports (IRepositories, IServices). Infra implements.
│     ├─ behavior/   ← Cross-cutting pipeline behaviors (logging, validation, tx).
│     ├─ middleware/ ← ASGI middleware (correlation-id, lifecycle).
│     ├─ validator/  ← Pydantic-level exception handlers.
│     └─ utilities/  ← Pure helpers (blob storage, time tracker, logging config).
│
├─ domain/           ← Enterprise rules. Zero external deps. Pure Python.
│  ├─ entities/      ← Aggregates / entities with invariants.
│  └─ dto/           ← Pydantic request/response DTOs (edge contracts).
│
└─ infrastructure/   ← Adapters for outer world.
   ├─ container.py          ← Composition root (DI wiring). dependency-injector.
   ├─ di/                   ← Mediator request_map builder + engine/session factories.
   ├─ data_access/          ← Repository implementations (SqlDapperExecutor + XML queries).
   ├─ services/             ← External integrations (email, sms, storage).
   └─ background_jobs/      ← Workers with graceful SIGTERM/SIGINT handling.
```

**Dependency rule**: `api → application → domain`. `infrastructure` implements interfaces defined in `application/common/interfaces/`. **Nothing** in `domain/` or `application/` may import from `infrastructure/` or FastAPI.

**CQRS via diator**: Every use case is a `Command`/`Query` dataclass + matching `Handler` that ends in `Handler`. The `build_request_map()` in `src/infrastructure/di/di.py` auto-binds them by name — *so the handler class name must be `{RequestName}Handler` and live next to the request*.

**DI via dependency-injector**: `Container` in `src/infrastructure/container.py` is the single composition root. Controllers use `@inject` + `Provide[Container.mediator]`. Never instantiate repositories or services directly in controllers or handlers.

---

## 2. What to preserve (invariants)

These are already production-correct. Do **not** regress them:

- **Pure ASGI `RequestLifecycleMiddleware`** — do NOT rewrite with `BaseHTTPMiddleware` (buffers bodies, breaks streaming).
- **Redis-backed rate limiting** via SlowAPI — counters must be shared across workers.
- **CORS + TrustedHost from env**, never `*`. `_get_allowed_origins()` / `_get_allowed_hosts()` are env-driven.
- **JSON structured logging to stdout only** — no FileHandler in containers.
- **Correlation ID propagated** via `scope["state"]["correlation_id"]` and emitted as `X-Correlation-Id` header.
- **Async SQLAlchemy pool tuning** (`pool_pre_ping`, `pool_recycle`, `pool_size`, `command_timeout`) in `Container.engine`.
- **Validation errors return 400** (not 422) with `correlation_id` in body — see `validator_handler.py`.
- **Health check does real dependency probes** (SELECT 1) — returns 503 on degraded, 200 on ok.
- **Non-root user in Dockerfile** (`appuser`, uid 1001), multi-stage build, `gunicorn -k uvicorn.workers.UvicornWorker`.
- **Graceful SIGTERM/SIGINT** in `background_jobs/worker.py` using `loop.add_signal_handler`.
- **XML-based QueryManager** with startup validation via `validate_required_queries()` — fail fast at boot, not on first request.

---

## 3. Production-grade transformation plan

The skeleton hits ~50% of production-grade. The remaining 50% is what elevates it to what large orgs run. Work is grouped into **eight workstreams** that can be delivered in parallel by specialized agents.

### WS-1 — Configuration & Settings
- Introduce `src/config/settings.py` with **Pydantic `BaseSettings`** (pydantic-settings). Typed, validated, env-source.
- Replace scattered `os.getenv(...)` with a single injected `Settings` singleton.
- Environment-specific profiles: `development`, `staging`, `production`, `test`.
- Secrets loaded from env/secret-manager (never committed). Validate required keys at startup.
- Delete module-level globals in `src/app_level.py` (already flagged as problematic).

### WS-2 — Database migrations (Alembic) & models
- Add **Alembic** in `migrations/` with async engine config pointing at `Settings.database_url`.
- Baseline migration for `tasks` and `notifications` tables matching current XML queries.
- `alembic upgrade head` runs as a pre-start job in docker-compose and k8s init container.
- Keep raw-SQL QueryManager (it's a valid data-access choice), but mirror the schema as SQLAlchemy `MetaData` so Alembic can autogenerate future changes.

### WS-3 — Security & AuthN/AuthZ
- Add **OAuth2 Bearer JWT** via `python-jose` or `authlib`. Issuer/audience/JWKS from settings.
- `src/api/dependencies/auth.py` with `get_current_user` and `require_scopes(...)`.
- Role/scope-based authorization helpers reusable across controllers.
- **Security headers middleware**: `Strict-Transport-Security`, `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Content-Security-Policy`.
- Secret scanning + `bandit` in CI. Dependency vuln scan via `pip-audit`.
- Replace `print()` and bare `except` usages that leak info (a few remain in `factories.py`).

### WS-4 — Observability (logs + metrics + traces)
- **OpenTelemetry**: auto-instrument FastAPI, SQLAlchemy, Redis, httpx. Export via OTLP to collector.
- Propagate `traceparent` and merge `correlation_id` into the current span's attributes.
- **Prometheus** `/metrics` endpoint via `prometheus-fastapi-instrumentator` (request count/latency/in-flight, DB pool, cache hit/miss).
- Enrich JSON log records with `trace_id`/`span_id`/`correlation_id` via a `logging.Filter`.
- Standard SLO dashboards doc'd under `docs/observability.md`.

### WS-5 — Resilience & External Integrations
- Re-enable **tenacity retry** wrappers on `SqlDapperExecutor.execute_*` (commented-out code already present). Retry only on `_RETRYABLE` transients.
- Add **circuit breaker** (`purgatory` or `pybreaker`) on outbound HTTP clients (OpenAI, Azure, S3).
- **httpx AsyncClient with timeouts + connection pool** as a DI-managed singleton; no ad-hoc clients.
- **Cache abstraction**: `ICache` interface + Redis implementation, with `cache-aside` decorator for queries.
- **Outbox pattern** table + publisher for reliable domain-event delivery.

### WS-6 — Testing
- `pytest` + `pytest-asyncio` already present. Add:
  - `tests/unit/` — pure domain/application tests. No I/O. Fast.
  - `tests/integration/` — repositories against a real Postgres (testcontainers-python).
  - `tests/e2e/` — FastAPI `TestClient`/`httpx.AsyncClient` hitting the app in-proc with a real DB.
- `conftest.py` with fixtures: `settings`, `container`, `db_session`, `client`, `auth_headers`.
- `coverage` target ≥ 85% on `application/` and `domain/`. CI fails below threshold.
- Contract tests for each controller's OpenAPI schema.

### WS-7 — Build, CI/CD, Tooling
- Migrate from `requirements.txt` → **`pyproject.toml`** (uv or Poetry). Keep requirements.txt as a lock export for Docker only if needed.
- Add `Makefile` / `justfile` with targets: `fmt`, `lint`, `type`, `test`, `run`, `migrate`, `docker-up`.
- **Pre-commit** hooks: `ruff` (lint+format), `mypy`, `bandit`, `detect-secrets`, `end-of-file-fixer`.
- `.github/workflows/ci.yml`: lint → type-check → test → build image → vuln scan → push to registry.
- `.github/workflows/cd.yml`: deploy via environment-gated workflow (manual approval for prod).
- Image signing via cosign; SBOM via syft.

### WS-8 — API & Domain Layer Polish
- **API versioning**: prefix all routers with `/api/v1`. Add a placeholder `v2` pattern doc.
- **Standard response envelope** for errors: `{error_code, message, details, correlation_id}`.
- **Domain exceptions** (`EntityNotFoundError`, `ValidationError`, `ConflictError`) mapped to HTTP via a single `exception_handler`. Remove raw `HTTPException(500, "...")` leaks.
- **Pagination envelope**: `{items, limit, offset, total, next_cursor}`.
- **Pydantic v2 DTOs** with `ConfigDict(from_attributes=True)`.
- Domain events on entities (e.g., `TaskCreated`) dispatched through the Mediator pipeline behavior.

---

## 4. Working conventions for Claude

- **Layer respect**: if an edit to `domain/` or `application/` pulls in FastAPI, SQLAlchemy, or httpx — stop and re-route through an interface in `application/common/interfaces/`.
- **Handler naming**: every `{Name}Command` / `{Name}Query` MUST have a sibling class `{Name}Handler`, in the same file or module with the snake_case filename matching the request (`create_task_command.py` ↔ `CreateTaskCommand` + `CreateTaskCommandHandler`). The auto-binder relies on this.
- **DI wiring**: every new repository/service is registered in `Container` and, if a handler needs it, passed into `SimpleContainer(...)` in `mediator`'s factory.
- **Settings**: once WS-1 lands, do not add new `os.getenv` calls — extend `Settings` instead.
- **Logging**: use `logging.getLogger(__name__)`. Never `print()`. Never log request/response bodies with PII.
- **Errors**: domain code raises domain exceptions. Controllers never catch generic `Exception`.
- **Tests**: every new command/query handler ships with at least one unit test + one integration test.
- **Commits**: conventional commits (`feat:`, `fix:`, `refactor:`, `chore:`, `docs:`, `test:`). Small PRs, one workstream at a time.

---

## 5. How to run (current)

```powershell
# Local dev
python local_app_run.py
# or
uvicorn asgi:app --reload --host 0.0.0.0 --port 5000

# Docker (API + worker + Redis)
docker compose up --build
docker compose logs api
docker compose down
```

Health: `GET /health` → 200 healthy, 503 degraded. Docs: `GET /swagger`.

---

## 6. Pointers for agents

Before implementing any workstream, read:
- `src/main.py` — app factory, middleware order, router auto-discovery.
- `src/infrastructure/container.py` — DI composition root.
- `src/infrastructure/di/di.py` — mediator auto-binding.
- `src/application/common/middleware/global_middleware.py` — the ASGI middleware pattern to emulate.
- `src/infrastructure/data_access/common/database_connector.py` — QueryManager + SqlDapperExecutor contracts.
- `src/application/common/utilities/logging_config.py` — JSON logger to extend (not replace) for trace-correlated logs.

When adding a new domain, scaffold:
```
src/domain/entities/{name}.py
src/domain/dto/{name}_dto.py
src/application/common/interfaces/I{Name}s.py
src/application/{name}s/commands/{verb}_{name}_command.py
src/application/{name}s/queries/{verb}_{name}_query.py
src/infrastructure/data_access/{name}s.py
src/api/controllers/{name}_controller.py
```
Register the repository in `Container`; pass it into `SimpleContainer(...)` where needed.
