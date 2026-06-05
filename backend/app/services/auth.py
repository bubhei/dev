"""Authentication service: credential checks, token issuance, rotation, 2FA.

All user lookups run under RLS, so login on a school subdomain only ever
resolves that school's users (the same email may exist at multiple schools).
"""

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import security
from app.core.config import settings
from app.models.session import Session
from app.models.user import User


class AuthError(Exception):
    """Raised for any authentication failure; mapped to HTTP 401 in the router."""

    def __init__(self, detail: str, code: str = "auth_error"):
        self.detail = detail
        self.code = code
        super().__init__(detail)


async def _load_user_by_email(db: AsyncSession, email: str) -> User | None:
    return await db.scalar(
        select(User).where(User.email == email.lower(), User.deleted_at.is_(None))
    )


async def _load_user_by_id(db: AsyncSession, user_id: uuid.UUID) -> User | None:
    return await db.scalar(select(User).where(User.id == user_id, User.deleted_at.is_(None)))


async def authenticate(db: AsyncSession, email: str, password: str, totp_code: str | None) -> User:
    user = await _load_user_by_email(db, email)
    # Verify a dummy hash even when the user is missing, to avoid leaking which
    # emails exist via response timing.
    if user is None:
        security.verify_password(password, security.hash_password("dummy"))
        raise AuthError("Invalid credentials")
    if not user.is_active:
        raise AuthError("Account is inactive", code="inactive")
    if not security.verify_password(password, user.hashed_password):
        raise AuthError("Invalid credentials")
    if user.totp_enabled:
        if not totp_code:
            raise AuthError("2FA code required", code="totp_required")
        if not security.verify_totp(user.totp_secret, totp_code):
            raise AuthError("Invalid 2FA code", code="totp_invalid")
    return user


async def issue_token_pair(
    db: AsyncSession, user: User, *, user_agent: str = "", ip: str = ""
) -> tuple[str, str]:
    access = security.create_access_token(str(user.id))
    refresh, jti = security.create_refresh_token(str(user.id))
    db.add(
        Session(
            user_id=user.id,
            jti=jti,
            expires_at=datetime.now(UTC) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
            user_agent=user_agent[:255],
            ip_address=ip[:64],
        )
    )
    return access, refresh


async def rotate_refresh_token(
    db: AsyncSession, refresh_token: str, *, user_agent: str = "", ip: str = ""
) -> tuple[str, str]:
    import jwt

    try:
        payload = security.decode_token(refresh_token, expected_type="refresh")
    except jwt.PyJWTError as exc:
        raise AuthError("Invalid refresh token") from exc

    jti = payload.get("jti")
    session = await db.scalar(select(Session).where(Session.jti == jti))
    if session is None:
        raise AuthError("Unknown refresh token")
    if session.revoked:
        # Reuse of a rotated token => likely theft. Revoke the whole chain.
        await revoke_all_for_user(db, session.user_id)
        raise AuthError("Refresh token reused; all sessions revoked", code="token_reuse")
    if session.expires_at < datetime.now(UTC):
        raise AuthError("Refresh token expired")

    user = await _load_user_by_id(db, uuid.UUID(payload["sub"]))
    if user is None or not user.is_active:
        raise AuthError("User unavailable")

    session.revoked = True  # rotation: old token can't be used again
    return await issue_token_pair(db, user, user_agent=user_agent, ip=ip)


async def revoke_refresh_token(db: AsyncSession, refresh_token: str) -> None:
    import jwt

    try:
        payload = security.decode_token(refresh_token, expected_type="refresh")
    except jwt.PyJWTError:
        return  # already useless; treat logout as idempotent
    session = await db.scalar(select(Session).where(Session.jti == payload.get("jti")))
    if session:
        session.revoked = True


async def revoke_all_for_user(db: AsyncSession, user_id: uuid.UUID) -> None:
    sessions = await db.scalars(
        select(Session).where(Session.user_id == user_id, Session.revoked.is_(False))
    )
    for s in sessions:
        s.revoked = True


async def change_password(
    db: AsyncSession, user: User, current_password: str, new_password: str
) -> None:
    """Self-service password change. Clears ``must_change_password`` and revokes
    other sessions so a leaked temporary password can't linger."""
    if not security.verify_password(current_password, user.hashed_password):
        raise AuthError("Current password is incorrect", code="invalid_password")
    if security.verify_password(new_password, user.hashed_password):
        raise AuthError("New password must be different", code="password_unchanged")
    user.hashed_password = security.hash_password(new_password)
    user.must_change_password = False
    await revoke_all_for_user(db, user.id)


# ---------------------------------------------------------------- 2FA
async def begin_totp_enrollment(db: AsyncSession, user: User) -> tuple[str, str]:
    secret = security.generate_totp_secret()
    user.totp_secret = secret
    uri = security.totp_provisioning_uri(secret, account_name=user.email)
    return secret, uri


async def confirm_totp(db: AsyncSession, user: User, code: str) -> None:
    if not user.totp_secret or not security.verify_totp(user.totp_secret, code):
        raise AuthError("Invalid 2FA code", code="totp_invalid")
    user.totp_enabled = True


async def disable_totp(db: AsyncSession, user: User, code: str) -> None:
    if not user.totp_enabled or not security.verify_totp(user.totp_secret or "", code):
        raise AuthError("Invalid 2FA code", code="totp_invalid")
    user.totp_enabled = False
    user.totp_secret = None
