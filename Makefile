# ==========================================================================
# Makefile — common developer tasks (WS-7)
#
# Works on Linux / macOS and on Windows via `make-for-windows` (GnuWin32)
# or Git-Bash. All recipes use `python -m <tool>` rather than bare binaries
# so they resolve against the active venv on every OS.
#
# IMPORTANT: Make requires TAB indentation — keep tabs, not spaces.
# ==========================================================================

# Default target when `make` is run with no args.
.DEFAULT_GOAL := help

# Python interpreter — override with `make PY=python3.12 test`.
PY ?= python

# Pass through args: `make test ARGS="-k foo"` etc.
ARGS ?=

.PHONY: help install install-dev fmt lint type test test-unit test-integration \
        test-e2e cov run migrate docker-up docker-down docker-logs clean \
        precommit-install precommit-run audit

help:
	@echo "Available targets:"
	@echo "  install           Install runtime deps (from pyproject)"
	@echo "  install-dev       Install runtime + dev deps (ruff/mypy/pytest/...)"
	@echo "  fmt               Format code with ruff"
	@echo "  lint              Lint code with ruff"
	@echo "  type              Type-check with mypy"
	@echo "  test              Run full pytest suite"
	@echo "  test-unit         Run only unit tests"
	@echo "  test-integration  Run integration tests (RUN_INTEGRATION=1)"
	@echo "  test-e2e          Run end-to-end tests"
	@echo "  cov               Run tests with coverage HTML report"
	@echo "  run               Start the API locally (uvicorn + reload)"
	@echo "  migrate           Run alembic upgrade head (when WS-2 lands)"
	@echo "  docker-up         docker compose up --build"
	@echo "  docker-down       docker compose down"
	@echo "  docker-logs       Tail api container logs"
	@echo "  audit             pip-audit + bandit (security scan)"
	@echo "  precommit-install Install git pre-commit hooks"
	@echo "  precommit-run     Run all pre-commit hooks on every file"
	@echo "  clean             Remove caches and build artifacts"

# --------------------------------------------------------------------------
# Install
# --------------------------------------------------------------------------
install:
	$(PY) -m pip install --upgrade pip
	$(PY) -m pip install -e .

install-dev:
	$(PY) -m pip install --upgrade pip
	$(PY) -m pip install -e ".[dev]"

# --------------------------------------------------------------------------
# Format / Lint / Type
# --------------------------------------------------------------------------
fmt:
	$(PY) -m ruff format src tests
	$(PY) -m ruff check --fix src tests

lint:
	$(PY) -m ruff check src tests
	$(PY) -m ruff format --check src tests

type:
	$(PY) -m mypy src --ignore-missing-imports

# --------------------------------------------------------------------------
# Tests
# --------------------------------------------------------------------------
test:
	$(PY) -m pytest $(ARGS)

test-unit:
	$(PY) -m pytest tests/unit -q $(ARGS)

test-integration:
	RUN_INTEGRATION=1 $(PY) -m pytest tests/integration -q $(ARGS)

test-e2e:
	$(PY) -m pytest tests/e2e -q $(ARGS)

cov:
	$(PY) -m pytest --cov=src --cov-report=term-missing --cov-report=html

# --------------------------------------------------------------------------
# App / infra
# --------------------------------------------------------------------------
run:
	$(PY) -m uvicorn asgi:app --reload --host 0.0.0.0 --port 5000

migrate:
	@echo "alembic migrations will be wired up in WS-2"
	# $(PY) -m alembic upgrade head

docker-up:
	docker compose up --build -d

docker-down:
	docker compose down

docker-logs:
	docker compose logs -f api

# --------------------------------------------------------------------------
# Security / hooks
# --------------------------------------------------------------------------
audit:
	$(PY) -m pip_audit || true
	$(PY) -m bandit -c pyproject.toml -r src -x tests || true

precommit-install:
	$(PY) -m pre_commit install

precommit-run:
	$(PY) -m pre_commit run --all-files

# --------------------------------------------------------------------------
# Housekeeping
# --------------------------------------------------------------------------
clean:
	$(PY) -c "import shutil, pathlib; [shutil.rmtree(p, ignore_errors=True) for p in pathlib.Path('.').rglob('__pycache__')]"
	$(PY) -c "import shutil; [shutil.rmtree(p, ignore_errors=True) for p in ['.pytest_cache', '.mypy_cache', '.ruff_cache', 'htmlcov', 'build', 'dist', '.coverage']]"
