"""Self-service password reset ("forgot password").

Request is tenant-scoped (the same email may exist at several schools, so the
school subdomain disambiguates via RLS). Confirmation briefly elevates to load
the user the (single-use, hashed) token points at, mirroring how auth resolves
identity cross-tenant. Requests never reveal whether an account exists.
"""

import logging
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import security
from app.core.config import settings
from app.models.password_reset import PasswordResetToken
from app.models.user import User
from app.services import providers
from app.services.auth import AuthError, revoke_all_for_user

logger = logging.getLogger("app.password_reset")


async def request_reset(db: AsyncSession, email: str) -> None:
    """Issue a reset token and email it. Always returns None (no enumeration).

    Runs in the tenant context set from the request subdomain, so the lookup is
    RLS-scoped to that school.
    """
    user = await db.scalar(
        select(User).where(User.email == email.lower(), User.deleted_at.is_(None))
    )
    if user is None or not user.is_active:
        return  # silent: don't reveal which emails/schools exist

    token, token_hash = security.generate_reset_token()
    db.add(
        PasswordResetToken(
            user_id=user.id,
            token_hash=token_hash,
            expires_at=datetime.now(UTC)
            + timedelta(minutes=settings.PASSWORD_RESET_EXPIRE_MINUTES),
        )
    )
    await db.flush()

    link = f"{settings.FRONTEND_URL}/reset-password?token={token}"
    body = (
        f"We received a request to reset your BioAttend password.\n\n"
        f"Reset it here (valid for {settings.PASSWORD_RESET_EXPIRE_MINUTES} minutes):\n{link}\n\n"
        f"If you didn't request this, you can ignore this email."
    )
    await providers.send_email(user.email, "Reset your BioAttend password", body)
    # In development the email provider is a mock, so surface the link for testing.
    if settings.ENVIRONMENT == "development":
        logger.info("Password reset link for %s: %s", user.email, link)


async def confirm_reset(db: AsyncSession, token: str, new_password: str) -> None:
    token_hash = security.hash_token(token)
    row = await db.scalar(
        select(PasswordResetToken).where(PasswordResetToken.token_hash == token_hash)
    )
    invalid = AuthError("Invalid or expired reset link", code="invalid_token")
    if row is None or row.used_at is not None or row.expires_at < datetime.now(UTC):
        raise invalid

    # The token alone proves identity; elevate to load the user across tenants.
    await db.execute(text("SELECT set_config('app.is_superuser', 'on', true)"))
    user = await _load_user(db, row.user_id)
    if user is None or not user.is_active:
        raise invalid

    user.hashed_password = security.hash_password(new_password)
    user.must_change_password = False
    row.used_at = datetime.now(UTC)
    await revoke_all_for_user(db, user.id)  # invalidate any existing sessions
    await db.flush()


async def _load_user(db: AsyncSession, user_id: uuid.UUID) -> User | None:
    return await db.scalar(select(User).where(User.id == user_id, User.deleted_at.is_(None)))
