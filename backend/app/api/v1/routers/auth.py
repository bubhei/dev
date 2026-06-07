"""Authentication endpoints — Keycloak-delegated.

Login, token refresh, password reset, and 2FA are all handled by Keycloak.
This module exposes only:
  GET  /auth/me      — return the authenticated DB user profile
  POST /auth/logout  — record a logout audit event
"""

from fastapi import APIRouter, Request, status

from app.api.deps import CurrentUser, DbSession
from app.schemas.auth import LogoutRequest, UserOut
from app.services import audit as audit_service
from app.services import auth as auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/me", response_model=UserOut)
async def me(user: CurrentUser) -> UserOut:
    """Return the current user's DB profile (role, permissions, school)."""
    return UserOut.from_user(user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    body: LogoutRequest,
    user: CurrentUser,
    request: Request,
    db: DbSession,
) -> None:
    """Record a logout audit event. The frontend must also revoke the KC token."""
    await auth_service.record_logout(db, user.id, reason="user")
    await audit_service.record(
        db,
        "auth.logout",
        entity_type="user",
        entity_id=user.id,
        actor_user_id=user.id,
        actor_label=user.email,
    )
