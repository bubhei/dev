"""Shared API dependencies: authenticated user and permission checks.

Authentication delegates to Keycloak: the access token is verified against
KC's JWKS endpoint (RS256). The 'sub' claim is the KC user ID; we use it to
look up the DB user row.
"""

import uuid
from collections.abc import Callable, Coroutine
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any

import jwt
from fastapi import Depends, Header, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import keycloak as kc_auth
from app.core.audit_context import update_audit_actor
from app.core.db import apply_tenant_guc, get_db
from app.core.tenant import TenantContext, get_tenant, set_tenant
from app.models.device import Device, DeviceStatus
from app.models.user import User
from app.services import auth as auth_service
from app.core import security  # still used for device API key verification

_bearer = HTTPBearer(auto_error=False)

DbSession = Annotated[AsyncSession, Depends(get_db)]


async def get_current_user(
    db: DbSession,
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> User:
    if credentials is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not authenticated")

    try:
        payload = kc_auth.verify_access_token(credentials.credentials)
    except jwt.PyJWTError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token") from exc

    keycloak_id: str | None = payload.get("sub")
    if not keycloak_id:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Token missing sub claim")

    # The school resolved from the host/subdomain (set by get_db).
    resolved_school = get_tenant().school_id

    # Briefly elevate to resolve the user across RLS, then pin the correct
    # tenant scope below before any business query runs.
    await db.execute(text("SELECT set_config('app.is_superuser', 'on', true)"))
    user = await auth_service.get_user_by_keycloak_id(db, keycloak_id)

    # Email-based fallback for super admin seeded before KC was configured
    if user is None:
        email: str | None = payload.get("email")
        if email:
            user = await auth_service.get_user_by_email_and_link_kc(db, email.lower(), keycloak_id)

    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "User unavailable")

    # Throttled last-seen update (~once per minute per user)
    _now = datetime.now(UTC)
    if user.last_seen_at is None or (_now - user.last_seen_at) > timedelta(seconds=60):
        user.last_seen_at = _now

    update_audit_actor(user.id, user.email)

    if user.is_super_admin:
        set_tenant(TenantContext(school_id=resolved_school, is_superuser=True))
    else:
        set_tenant(TenantContext(school_id=user.school_id, is_superuser=False))
    await apply_tenant_guc(db)

    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


async def get_current_device(
    db: DbSession,
    x_device_key: Annotated[str | None, Header()] = None,
) -> Device:
    """Authenticate a device by its API key (unchanged — devices use their own key scheme)."""
    invalid = HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid device credentials")
    if not x_device_key:
        raise invalid
    parsed = security.split_device_api_key(x_device_key)
    if parsed is None:
        raise invalid
    key_id, secret = parsed

    await db.execute(text("SELECT set_config('app.is_superuser', 'on', true)"))
    device = await db.scalar(
        select(Device).where(Device.api_key_id == key_id, Device.deleted_at.is_(None))
    )
    if device is None or not security.verify_password(secret, device.api_key_hash):
        raise invalid
    if device.status == DeviceStatus.revoked:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Device has been revoked")

    set_tenant(TenantContext(school_id=device.school_id, is_superuser=False))
    await apply_tenant_guc(db)
    return device


CurrentDevice = Annotated[Device, Depends(get_current_device)]


def require_school(user: CurrentUser) -> uuid.UUID:
    if user.is_super_admin:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Platform admins cannot access school-level resources directly. "
            "Use the school management endpoints instead.",
        )
    school_id = get_tenant().school_id
    if school_id is None:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "This endpoint requires a school context (use the school subdomain).",
        )
    return school_id


SchoolId = Annotated[uuid.UUID, Depends(require_school)]


async def require_super_admin(user: CurrentUser) -> User:
    if not user.is_super_admin:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Super admin only")
    return user


def require_permission(
    *codes: str,
) -> Callable[[User], Coroutine[Any, Any, User]]:
    async def _checker(user: CurrentUser) -> User:
        if user.is_super_admin:
            return user
        missing = set(codes) - user.permission_codes
        if missing:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                f"Missing permission(s): {', '.join(sorted(missing))}",
            )
        return user

    return _checker
