"""OAuth2 Bearer JWT authentication dependencies.

Usage in a controller::

    from fastapi import Depends
    from src.api.dependencies.auth import CurrentUser, get_current_user, require_scopes

    @router.get("/me")
    async def me(user: CurrentUser = Depends(get_current_user)):
        return {"sub": user.sub}

    @router.post("/admin", dependencies=[Depends(require_scopes("admin:write"))])
    async def admin_action(): ...

When ``settings.auth_enabled`` is ``False`` (default), :func:`get_current_user`
returns an :class:`AnonymousUser` so existing routes keep working without a
token. Once the operator sets ``AUTH_ENABLED=true`` and provides
``JWT_ISSUER`` / ``JWT_AUDIENCE`` / ``JWT_PUBLIC_KEY`` (or ``JWT_JWKS_URL``),
the dependency becomes fully enforcing.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer

from src.config import get_settings

# ``auto_error=False`` — we do our own 401 message + WWW-Authenticate header so
# we can short-circuit when auth is disabled and still return a consistent
# error envelope when it isn't.
_oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/token", auto_error=False)


@dataclass(slots=True)
class CurrentUser:
    """Authenticated principal extracted from a validated JWT."""

    sub: str
    scopes: list[str] = field(default_factory=list)
    claims: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class AnonymousUser(CurrentUser):
    """Synthetic principal returned when ``auth_enabled`` is False.

    Kept as a subclass of :class:`CurrentUser` so handler type hints don't
    need to branch.
    """

    sub: str = "anonymous"
    scopes: list[str] = field(default_factory=list)
    claims: dict[str, Any] = field(default_factory=dict)


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def _decode_token(token: str) -> dict[str, Any]:
    """Validate signature + ``iss``/``aud`` claims and return the payload.

    Imports ``jose`` lazily so the module can still be imported (and the app
    can still boot with ``auth_enabled=False``) on hosts that haven't
    installed ``python-jose`` yet.
    """

    try:
        from jose import jwt  # type: ignore[import-not-found]
        from jose.exceptions import JWTError  # type: ignore[import-not-found]
    except ImportError as exc:  # pragma: no cover - depends on env
        raise _unauthorized(
            "Authentication backend is not installed on this server."
        ) from exc

    settings = get_settings()

    key: Any = settings.jwt_public_key
    if settings.jwt_jwks_url:
        # JWKS-based key discovery is deferred to a follow-up; for now prefer
        # the configured static public key when both are set.
        key = settings.jwt_public_key or settings.jwt_jwks_url

    if not key:
        raise _unauthorized("Server is missing a JWT verification key.")

    try:
        payload: dict[str, Any] = jwt.decode(
            token,
            key,
            algorithms=[settings.jwt_algorithm],
            audience=settings.jwt_audience or None,
            issuer=settings.jwt_issuer or None,
            options={
                "verify_aud": bool(settings.jwt_audience),
                "verify_iss": bool(settings.jwt_issuer),
                "verify_signature": True,
            },
        )
    except JWTError as exc:
        raise _unauthorized(f"Invalid authentication token: {exc}") from exc

    return payload


def _extract_scopes(claims: dict[str, Any]) -> list[str]:
    """Accept OAuth2 ``scope`` (space-delimited) or ``scopes`` (list)."""
    raw = claims.get("scope") or claims.get("scopes") or []
    if isinstance(raw, str):
        return [s for s in raw.split() if s]
    if isinstance(raw, list):
        return [str(s) for s in raw if s]
    return []


async def get_current_user(
    token: str | None = Depends(_oauth2_scheme),
) -> CurrentUser:
    """Resolve the authenticated user for the current request.

    When ``settings.auth_enabled`` is False this returns an
    :class:`AnonymousUser` so existing controllers continue to work.
    """
    settings = get_settings()

    if not settings.auth_enabled:
        return AnonymousUser()

    if not token:
        raise _unauthorized("Not authenticated.")

    claims = _decode_token(token)
    sub = str(claims.get("sub") or "")
    if not sub:
        raise _unauthorized("Token is missing 'sub' claim.")

    return CurrentUser(sub=sub, scopes=_extract_scopes(claims), claims=claims)


def require_scopes(*required: str) -> Callable[..., CurrentUser]:
    """Dependency factory enforcing that the token carries all ``required`` scopes.

    Returns a callable dependency — use as::

        dependencies=[Depends(require_scopes("tasks:write"))]
    """

    async def _dep(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        # When auth is off every caller is anonymous; don't pretend they have
        # scopes they didn't prove.
        settings = get_settings()
        if not settings.auth_enabled:
            return user

        missing = [s for s in required if s not in user.scopes]
        if missing:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Missing required scope(s): {', '.join(missing)}",
            )
        return user

    return _dep
