# Commands to setup and run application

install python 3.14+ version

create .venv, select python version 3.14+ and install all packages using -  pip install -r requirements.txt (It will take time)

To RUN Application : uvicorn asgi:app --reload --host 0.0.0.0 --port 5000 (windows)
                  python local_app_run.py (keep this file open and start debugging - acts as a startup file)



# Docker

Build and start all services defined in your Compose file:
    
    docker compose up --build (if image created then - docker compose up )

    This command will:

        Build the Docker image using your Dockerfile (since you used build: in the docker-compose.yml)

        Create and start all services (api, worker, and any others) as defined.

        Attach the logs to your terminal by default, so you’ll see output from both API and worker containers.

Run in backgound (detached mode) : 
    docker compose up -d --build

To stop and remove containers, networks, and volumes defined in the Compose file:
    docker compose down


To view logs for a specific service later:
    docker compose logs api

If you change code and want to rebuild the image:
    docker compose build
    docker compose up -d


# Development (WS-7)

## One-time setup

```bash
# Use Python 3.12+. Create and activate a venv, then:
pip install -e ".[dev]"      # installs runtime + dev deps from pyproject.toml
pre-commit install           # enables git hooks (ruff/mypy/bandit/detect-secrets)
```

`requirements.txt` is still used by the Docker image — do not delete it.
For local development the canonical dep source is `pyproject.toml`.

## Everyday commands

All tasks are exposed through the `Makefile` (works on Linux/macOS and on
Windows via `make-for-windows` or Git-Bash). Commands use `python -m <tool>`
so they pick up the active venv on every OS.

| Command                  | What it does                                              |
|--------------------------|-----------------------------------------------------------|
| `make fmt`               | Auto-format + auto-fix lint issues with ruff              |
| `make lint`              | Lint and format-check (no writes) — same checks as CI     |
| `make type`              | Static type-check with mypy                               |
| `make test`              | Run the full pytest suite with coverage                   |
| `make test-unit`         | Fast unit tests only (no I/O, no DB)                      |
| `make test-integration`  | Runs integration tests — needs Docker, `RUN_INTEGRATION=1`|
| `make cov`               | Coverage run with HTML report at `htmlcov/index.html`     |
| `make audit`             | `bandit` + `pip-audit` security scans                     |
| `make precommit-run`     | Run all pre-commit hooks against every file               |
| `make run`               | Start the API locally (uvicorn with reload)               |
| `make docker-up`         | Start the full docker-compose stack                       |
| `make clean`             | Remove `__pycache__/`, `.pytest_cache/`, `htmlcov/`, etc. |

## Test tiers

```
tests/
├─ unit/          pure domain + application — fast, in-memory, no I/O
├─ integration/   real Postgres via testcontainers (RUN_INTEGRATION=1)
└─ e2e/           FastAPI app in-process via httpx.AsyncClient (RUN_E2E=1)
```

- A plain `pytest` run executes **unit tests only** — integration/e2e are
  auto-skipped unless their env flag is set. See `tests/integration/README.md`
  for details.

## CI / CD

- `.github/workflows/ci.yml` — lint, type-check, security, unit tests, and a
  non-pushing Docker image build. Runs on every push and on PRs to `main`.
- `.github/workflows/cd.yml` — `workflow_dispatch`-only stub gated by the
  `production` environment. Real deploy wiring lands later.


# Database migrations (Alembic)

Schema changes are managed with Alembic. The baseline lives at
`migrations/versions/0001_baseline.py` and mirrors the schema historically
defined by the raw-SQL XML queries.

Create a new revision (after changing a model in
`src/infrastructure/data_access/models/`):

    alembic revision --autogenerate -m "describe your change"

Apply migrations to the database pointed at by `DATABASE_URL`
(or `POSTGRE_CONNECTION_STRING`):

    alembic upgrade head

Run migrations inside the container stack (opt-in profile):

    docker compose --profile migrate run --rm migrate

The ORM models under `src/infrastructure/data_access/models/` exist **only**
for Alembic autogenerate. Application repositories continue to use the
raw-SQL `QueryManager` / `SqlDapperExecutor` path.
