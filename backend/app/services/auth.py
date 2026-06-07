"""Authentication service — Keycloak-delegated.

Login/logout/2FA are now handled entirely by Keycloak. This module:
- Looks up the DB user by keycloak_id after token verification
- Records login/logout audit sessions
- Provides the user-creation helper used by onboarding
"""

import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.session import Session
from app.models.user import User


class AuthError(Exception):
    def __init__(self, detail: str, code: str = "auth_error"):
        self.detail = detail
        self.code = code
        super().__init__(detail)


async def get_user_by_keycloak_id(
    db: AsyncSession, keycloak_id: str
) -> User | None:
    return await db.scalar(
        select(User).where(
            User.keycloak_id == keycloak_id,
            User.deleted_at.is_(None),
        )
    )


async def get_user_by_email_and_link_kc(
    db: AsyncSession, email: str, keycloak_id: str
) -> User | None:
    """Email-based fallback for users seeded before KC was configured.

    If found and keycloak_id is not yet set, links the KC sub to the DB row.
    """
    user = await db.scalar(
        select(User).where(
            User.email == email,
            User.keycloak_id.is_(None),
            User.deleted_at.is_(None),
        )
    )
    if user is not None:
        user.keycloak_id = keycloak_id
        await db.flush()
    return user


async def get_user_by_id(db: AsyncSession, user_id: uuid.UUID) -> User | None:
    return await db.scalar(
        select(User).where(User.id == user_id, User.deleted_at.is_(None))
    )


async def record_login(
    db: AsyncSession,
    user_id: uuid.UUID,
    *,
    keycloak_session_id: str | None = None,
    user_agent: str = "",
    ip: str = "",
) -> Session:
    session = Session(
        user_id=user_id,
        keycloak_session_id=keycloak_session_id,
        user_agent=user_agent[:255],
        ip_address=ip[:64],
    )
    db.add(session)
    return session


async def record_logout(
    db: AsyncSession,
    user_id: uuid.UUID,
    reason: str = "user",
) -> None:
    """Mark the most recent open session as logged out."""
    session = await db.scalar(
        select(Session).where(
            Session.user_id == user_id,
            Session.logout_reason.is_(None),
        )
    )
    if session:
        session.logout_reason = reason
