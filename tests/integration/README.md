# Integration tests

These tests exercise real adapters (repositories, HTTP clients, Redis, etc.)
against **real backing services** — not mocks. The goal is to catch bugs that
only surface when the code meets a real Postgres / Redis / S3 API.

## How it works

We use [testcontainers-python](https://testcontainers-python.readthedocs.io/) to
spin up ephemeral Postgres containers per test session. The container's
`DATABASE_URL` is injected into the app via env vars, the SQL schema is
applied (will migrate via Alembic once WS-2 lands), and each test runs inside
a transaction that is rolled back at teardown.

## Running

Integration tests are **skipped by default** so that a plain `pytest` run stays
fast and hermetic on a developer laptop with no Docker daemon.

Opt in with the `RUN_INTEGRATION` env var:

```bash
# Linux / macOS
RUN_INTEGRATION=1 pytest tests/integration -q

# Windows (PowerShell)
$env:RUN_INTEGRATION="1"; pytest tests/integration -q

# Or via the Makefile
make test-integration
```

## Prerequisites

- Docker Desktop (or any OCI-compatible runtime) running locally.
- The `testcontainers[postgres]` extra installed (`pip install -e ".[dev]"`).
- Network access the first time (to pull `postgres:16-alpine`).

## Writing a new integration test

1. Put the file under `tests/integration/` with a `test_` prefix.
2. Guard the whole module with
   `pytestmark = pytest.mark.skipif(not os.getenv("RUN_INTEGRATION"), reason="...")`
   so CI without Docker simply skips the file instead of erroring.
3. Use the `pg_container` fixture (to be added alongside WS-2) to obtain a
   fresh DATABASE_URL scoped to the test session.
4. Keep tests **hermetic**: each test should set up and clean up its own rows,
   or rely on transactional rollback.

## Why not mock the repository?

Unit tests (`tests/unit/`) already cover handler/domain logic with fakes.
Integration tests exist specifically to verify that **SQL dialects, driver
quirks, and transaction boundaries** behave as expected. Mocking those defeats
the purpose.
