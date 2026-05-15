"""Domain-level exceptions.

These exceptions express *business* errors in a framework-agnostic way.
The API layer (`src/api/exception_handlers.py`) maps each class to an HTTP
status code + a standard JSON error envelope. Domain and application code
should raise these — never `HTTPException` — so the domain stays pure.

All domain exceptions carry:
    message: human-readable description (safe to surface outside prod).
    code:    stable machine-readable string (e.g. ``task_not_found``).
    details: optional structured payload for clients (field errors, etc.).
"""

from __future__ import annotations

from typing import Any


class DomainError(Exception):
    """Base class for all domain-layer exceptions.

    Subclasses pair with an HTTP status in ``api/exception_handlers.py``.
    """

    #: Default ``code`` used when the caller omits one. Subclasses override.
    default_code: str = "domain_error"

    def __init__(
        self,
        message: str,
        code: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message: str = message
        self.code: str = code or self.default_code
        self.details: dict[str, Any] | None = details

    def __str__(self) -> str:  # pragma: no cover - trivial
        return self.message


class EntityNotFoundError(DomainError):
    """A requested aggregate/entity does not exist. Maps to HTTP 404."""

    default_code = "not_found"


class DomainValidationError(DomainError):
    """An invariant/business-rule validation failed. Maps to HTTP 400.

    Distinct from ``RequestValidationError`` (Pydantic edge-of-app input
    errors) — this is for rules enforced *inside* the domain layer.
    """

    default_code = "validation_error"


class ConflictError(DomainError):
    """State conflict (duplicate key, version mismatch, ...). Maps to 409."""

    default_code = "conflict"


class UnauthorizedError(DomainError):
    """Caller is not authenticated. Maps to HTTP 401."""

    default_code = "unauthorized"


class ForbiddenError(DomainError):
    """Caller is authenticated but not allowed. Maps to HTTP 403."""

    default_code = "forbidden"
