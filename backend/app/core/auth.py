import secrets
from typing import Annotated

from fastapi import Header

from app.core.config import settings
from app.core.errors import AppError


def require_admin_api_key(
    x_admin_api_key: Annotated[str | None, Header(alias="X-Admin-API-Key")] = None,
) -> str:
    """Enforce backend admin API key authentication using constant-time comparison.

    - Unconfigured server key -> 503 (never fail open)
    - Missing header -> 401
    - Invalid key -> 403
    """
    configured_key = settings.ADMIN_API_KEY
    if not configured_key or not configured_key.strip():
        raise AppError(
            status_code=503,
            error_code="ADMIN_AUTH_UNCONFIGURED",
            message="Admin API authentication is not configured on the server.",
        )

    if x_admin_api_key is None or not x_admin_api_key.strip():
        raise AppError(
            status_code=401,
            error_code="ADMIN_AUTH_REQUIRED",
            message="Missing X-Admin-API-Key header.",
        )

    if not secrets.compare_digest(x_admin_api_key, configured_key):
        raise AppError(
            status_code=403,
            error_code="ADMIN_AUTH_INVALID",
            message="Invalid X-Admin-API-Key.",
        )

    return "admin-api-key"
