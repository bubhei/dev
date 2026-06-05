"""Shared API dependencies: authenticated user and permission checks."""

import uuid
from collections.abc import Callable, Coroutine
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any

import jwt
from fastapi import Depends, Header, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import security
from app.core.audit_context import update_audit_actor
from app.core.db import apply_tenant_guc, get_db
from app.core.tenant import TenantContext, get_tenant, set_tenant
from app.models.device import Device, DeviceStatus
from app.models.user import User

_bearer = HTTPBearer(auto_error=False)

DbSession = Annotated[AsyncSession, Depends(get_db)]


# Endpoints a user with a pending forced password change may still reach, so
# they can actually rotate their credential (and read their own state / log out).
_PASSWORD_CHANGE_EXEMPT = ("/auth/change-password", "/auth/me", "/auth/logout")


async def get_current_user(
    db: DbSession,
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> User:
    if credentials is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not authenticated")
    try:
        payload = security.decode_token(credentials.credentials, expected_type="access")
    except jwt.PyJWTError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token") from exc

    # The school resolved from the host/subdomain (set by get_db).
    resolved_school = get_tenant().school_id

    # Authentication is cross-tenant by nature: the signed token *is* the proof
    # of identity. Briefly elevate to resolve the user by id from RLS, then pin
    # the correct tenant scope below before any business query runs.
    await db.execute(text("SELECT set_config('app.is_superuser', 'on', true)"))
    user = await db.scalar(
        select(User).where(User.id == uuid.UUID(payload["sub"]), User.deleted_at.is_(None))
    )
    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "User unavailable")

    # Track activity for the platform "active users" view, throttled to ~once a
    # minute so it isn't a write on every single request.
    _now = datetime.now(UTC)
    if user.last_seen_at is None or (_now - user.last_seen_at) > timedelta(seconds=60):
        user.last_seen_at = _now

    # Server-side enforcement of the forced password change: a flagged user is
    # blocked from every endpoint except changing their password (client-side
    # routing alone is not a security boundary).
    if user.must_change_password and not request.url.path.endswith(_PASSWORD_CHANGE_EXEMPT):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            detail={"code": "password_change_required", "message": "Password change required"},
        )

    update_audit_actor(user.id, user.email)

    if user.is_super_admin:
        # Keep the school resolved from the subdomain so a super admin can act
        # *within* a chosen school (e.g. create its first admin); else platform.
        set_tenant(TenantContext(school_id=resolved_school, is_superuser=True))
    else:
        # A normal user is always pinned to their own school, regardless of the
        # subdomain claimed in the request (defense in depth against spoofing).
        set_tenant(TenantContext(school_id=user.school_id, is_superuser=False))
    await apply_tenant_guc(db)

    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


async def get_current_device(
    db: DbSession,
    x_device_key: Annotated[str | None, Header()] = None,
) -> Device:
    """Authenticate a device by its API key and pin the request to its school.

    Like user auth, device auth is cross-tenant by nature: we elevate briefly to
    find the device by its (indexed) key_id, verify the secret, then pin the
    tenant scope to the device's school for the rest of the request.
    """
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
    """Resolve the request's school, requiring a tenant context (subdomain).

    Depends on the authenticated user so the tenant scope is already pinned
    (see get_current_user) before it is read.
    """
    school_id = get_tenant().school_id
    if school_id is None:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "This endpoint requires a school context (use the school subdomain).",
        )
    return school_id


SchoolId = Annotated[uuid.UUID, Depends(require_school)]


async def require_super_admin(user: CurrentUser) -> User:
    """Allow only the platform super admin (e.g. to manage a school's permission pool)."""
    if not user.is_super_admin:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Super admin only")
    return user


def require_permission(
    *codes: str,
) -> Callable[[User], Coroutine[Any, Any, User]]:
    """Dependency factory: require ALL of the given permission codes.

    Super admins implicitly hold every permission.
    """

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
