"""Test suite root (WS-6).

Three tiers:
  - tests/unit        — pure domain/application logic, no I/O. Fast.
  - tests/integration — repositories against a real Postgres (testcontainers).
  - tests/e2e         — FastAPI app in-process via httpx.AsyncClient.
"""
